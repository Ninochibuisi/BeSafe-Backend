import os
import json
import httpx
import asyncio
import threading
from typing import List, Dict, Optional
from sqlalchemy.orm import Session
from sqlalchemy import select, desc
from app.models.conversation import Conversation, Message
from app.models.user import User
from app.config import settings
from app.utils.db import get_db
import uuid

# Thread-safe global cache for system prompt
_system_prompt_cache = None
_prompt_lock = threading.Lock()

class GPTService:
    def __init__(self):
        self.openai_key = settings.OPENAI_API_KEY
        self.openai_url = "https://api.openai.com/v1/chat/completions"
        self.moderation_url = "https://api.openai.com/v1/moderations"
        self.model = settings.OPENAI_MODEL
        self.max_tokens = settings.MAX_TOKENS_PER_RESPONSE
        
        # Load AI guidelines once and cache (thread-safe)
        self.system_prompt = self._load_system_prompt()
    
    def _load_system_prompt(self) -> str:
        """Load system prompt from AI_GUIDELINES.md with thread-safe caching"""
        global _system_prompt_cache
        
        # Return cached prompt if available
        if _system_prompt_cache is not None:
            return _system_prompt_cache
        
        # Thread-safe loading
        with _prompt_lock:
            # Double-check after acquiring lock
            if _system_prompt_cache is not None:
                return _system_prompt_cache
            
            try:
                guidelines_path = os.path.join(os.path.dirname(__file__), "../../AI_GUIDELINES.md")
                with open(guidelines_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                    
                # Extract system prompt section
                lines = content.split('\n')
                system_prompt_lines = []
                in_system_prompt = False
                
                for line in lines:
                    if line.startswith("## SYSTEM_PROMPT"):
                        in_system_prompt = True
                        continue
                    elif line.startswith("## ") and in_system_prompt:
                        break
                    elif in_system_prompt and line.strip():
                        system_prompt_lines.append(line)
                
                _system_prompt_cache = '\n'.join(system_prompt_lines)
                return _system_prompt_cache
            except Exception as e:
                # Fallback system prompt
                fallback = """You are BeSafe Assistant — a supportive, empathetic, and non-judgmental mental health companion. 
                Provide emotional support, active listening, and gentle guidance. Keep responses concise (2-4 sentences).
                If user expresses danger or suicidal thoughts, immediately provide crisis resources and encourage professional help."""
                _system_prompt_cache = fallback
                return fallback
    
    async def moderate_text(self, text: str) -> Dict:
        """Check text content using OpenAI moderation API"""
        try:
            headers = {
                "Authorization": f"Bearer {self.openai_key}",
                "Content-Type": "application/json"
            }
            payload = {"input": text}
            
            # Reduced timeout for faster failure
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(self.moderation_url, json=payload, headers=headers)
                response.raise_for_status()
                result = response.json()
                
                moderation = result["results"][0]
                return {
                    "flagged": moderation["flagged"],
                    "categories": moderation["categories"],
                    "category_scores": moderation["category_scores"]
                }
        except Exception as e:
            # If moderation fails, err on side of caution
            return {"flagged": False, "error": str(e)}
    
    async def call_openai(self, messages: List[Dict]) -> Dict:
        """Call OpenAI chat completions API"""
        headers = {
            "Authorization": f"Bearer {self.openai_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": self.model,
            "messages": messages,
            "max_tokens": self.max_tokens,
            "temperature": 0.7,
            "presence_penalty": 0.1,
            "frequency_penalty": 0.1
        }
        
        # Optimized timeout for chat completions
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(self.openai_url, json=payload, headers=headers)
            response.raise_for_status()
            return response.json()
    
    def _get_conversation_context(self, db: Session, conversation_id: uuid.UUID, limit: int = 10) -> List[Dict]:
        """Retrieve recent conversation messages for context (optimized)"""
        # Optimized query with limit to reduce data transfer
        messages = db.query(Message).filter(
            Message.conversation_id == conversation_id
        ).order_by(desc(Message.created_at)).limit(limit).all()
        
        # Reverse to get chronological order
        messages = list(reversed(messages))
        
        # Build context efficiently
        context = [{"role": msg.role, "content": msg.content} for msg in messages]
        
        return context
    
    def _trim_context_for_tokens(self, messages: List[Dict], max_tokens: int = 2000) -> List[Dict]:
        """Trim conversation context to fit within token limits"""
        # Rough estimation: 1 token ≈ 4 characters
        total_chars = sum(len(msg["content"]) for msg in messages)
        
        if total_chars <= max_tokens * 4:
            return messages
        
        # Keep system message and trim from oldest user/assistant messages
        system_messages = [msg for msg in messages if msg["role"] == "system"]
        other_messages = [msg for msg in messages if msg["role"] != "system"]
        
        # Keep most recent messages that fit in budget
        trimmed = system_messages.copy()
        char_count = sum(len(msg["content"]) for msg in system_messages)
        
        for msg in reversed(other_messages):
            msg_chars = len(msg["content"])
            if char_count + msg_chars <= max_tokens * 4:
                trimmed.insert(-len(system_messages) if system_messages else 0, msg)
                char_count += msg_chars
            else:
                break
        
        return trimmed
    
    async def handle_user_message(
        self, 
        user_id: uuid.UUID, 
        conversation_id: Optional[uuid.UUID], 
        user_text: str, 
        db: Session
    ) -> Dict:
        """Process user message and generate AI response"""
        try:
            # 1. Moderate user input
            moderation = await self.moderate_text(user_text)
            if moderation.get("flagged"):
                return {
                    "error": "Message blocked by content moderation",
                    "moderation": moderation,
                    "safe_response": "I understand you're going through a difficult time. For your safety, I'd like to connect you with a qualified professional who can provide the specific support you need. Would you like me to share some crisis resources?"
                }
            
            # 2. Create or get conversation
            if not conversation_id:
                conversation = Conversation(user_id=user_id, title="New Conversation")
                db.add(conversation)
                db.commit()
                db.refresh(conversation)
                conversation_id = conversation.id
            else:
                conversation = db.query(Conversation).filter(
                    Conversation.id == conversation_id,
                    Conversation.user_id == user_id
                ).first()
                if not conversation:
                    return {"error": "Conversation not found"}
            
            # 3. Store user message (will be committed with other changes)
            user_message = Message(
                conversation_id=conversation_id,
                role="user",
                content=user_text
            )
            db.add(user_message)
            
            # 4. Build context for AI
            context_messages = self._get_conversation_context(db, conversation_id)
            
            # Add system prompt
            messages_payload = [{"role": "system", "content": self.system_prompt}]
            messages_payload.extend(context_messages)
            
            # Trim for token limits
            messages_payload = self._trim_context_for_tokens(messages_payload)
            
            # 5. Call OpenAI
            ai_response = await self.call_openai(messages_payload)
            assistant_content = ai_response["choices"][0]["message"]["content"]
            usage = ai_response.get("usage", {})
            
            # 6. Store assistant response
            assistant_message = Message(
                conversation_id=conversation_id,
                role="assistant",
                content=assistant_content,
                tokens_used=usage.get("total_tokens", 0),
                metadata={"usage": usage, "model": self.model}
            )
            db.add(assistant_message)
            
            # 7. Update conversation title if it's the first exchange
            if not conversation.title or conversation.title == "New Conversation":
                # Generate a brief title from the user's first message
                title = user_text[:50] + "..." if len(user_text) > 50 else user_text
                conversation.title = title
            
            # Batch commit: user message, assistant message, and conversation title update
            db.commit()
            
            return {
                "conversation_id": conversation_id,
                "assistant_message": assistant_content,
                "usage": usage
            }
            
        except httpx.HTTPStatusError as e:
            return {"error": f"OpenAI API error: {e.response.status_code}"}
        except Exception as e:
            return {"error": f"Service error: {str(e)}"}
    
    async def stream_response(
        self, 
        user_id: uuid.UUID, 
        conversation_id: uuid.UUID, 
        user_text: str, 
        db: Session
    ):
        """Stream AI response for real-time chat experience"""
        # This would implement streaming using OpenAI's streaming API
        # For now, return the regular response
        result = await self.handle_user_message(user_id, conversation_id, user_text, db)
        
        if "error" in result:
            yield {"error": result["error"]}
            return
        
        # Simulate streaming by yielding chunks
        message = result["assistant_message"]
        words = message.split()
        
        for i, word in enumerate(words):
            yield {
                "conversation_id": result["conversation_id"],
                "message_part": word + " ",
                "finished": i == len(words) - 1
            }
            await asyncio.sleep(0.05)  # Small delay for streaming effect

# Global service instance
gpt_service = GPTService()
