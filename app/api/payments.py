from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from typing import Dict
import stripe
import httpx
from app.utils.db import get_db
from app.utils.jwt import get_current_user
from app.models.user import User
from app.models.plan import Plan
from app.models.subscription import Subscription
from app.config import settings

router = APIRouter(prefix="/api/payments")

# Initialize Stripe
stripe.api_key = settings.STRIPE_SECRET_KEY

@router.post("/checkout")
async def create_checkout_session(
    plan_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create Stripe/Paystack checkout session"""
    plan = db.query(Plan).filter(Plan.id == plan_id).first()
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")
    
    try:
        if plan.currency == "USD":
            # Stripe checkout for USD
            session = stripe.checkout.Session.create(
                payment_method_types=['card'],
                line_items=[{
                    'price_data': {
                        'currency': plan.currency.lower(),
                        'product_data': {
                            'name': f'BeSafe AI - {plan.name}',
                            'description': f'Mental health companion subscription',
                        },
                        'unit_amount': plan.amount,
                        'recurring': {'interval': 'month'},
                    },
                    'quantity': 1,
                }],
                mode='subscription',
                success_url=f"{settings.FRONTEND_URL}/success?session_id={{CHECKOUT_SESSION_ID}}",
                cancel_url=f"{settings.FRONTEND_URL}/pricing",
                metadata={
                    'user_id': str(current_user.id),
                    'plan_id': str(plan.id)
                }
            )
            return {"checkout_url": session.url, "session_id": session.id}
        
        elif plan.currency == "NGN":
            # Paystack checkout for NGN
            paystack_url = "https://api.paystack.co/transaction/initialize"
            headers = {
                "Authorization": f"Bearer {settings.PAYSTACK_SECRET_KEY}",
                "Content-Type": "application/json"
            }
            payload = {
                "email": current_user.email,
                "amount": plan.amount,  # Paystack expects amount in kobo
                "currency": "NGN",
                "plan": plan.slug,
                "callback_url": f"{settings.FRONTEND_URL}/success",
                "metadata": {
                    "user_id": str(current_user.id),
                    "plan_id": str(plan.id)
                }
            }
            
            async with httpx.AsyncClient() as client:
                response = await client.post(paystack_url, json=payload, headers=headers)
                response.raise_for_status()
                result = response.json()
                
                return {
                    "checkout_url": result["data"]["authorization_url"],
                    "reference": result["data"]["reference"]
                }
        
        else:
            raise HTTPException(status_code=400, detail="Unsupported currency")
            
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Payment initialization failed: {str(e)}"
        )

@router.post("/webhook/stripe")
async def stripe_webhook(request: Request, db: Session = Depends(get_db)):
    """Handle Stripe webhook events"""
    payload = await request.body()
    sig_header = request.headers.get('stripe-signature')
    
    try:
        event = stripe.Webhook.construct_event(
            payload, sig_header, settings.STRIPE_WEBHOOK_SECRET
        )
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid payload")
    except stripe.error.SignatureVerificationError:
        raise HTTPException(status_code=400, detail="Invalid signature")
    
    if event['type'] == 'checkout.session.completed':
        session = event['data']['object']
        user_id = session['metadata']['user_id']
        plan_id = session['metadata']['plan_id']
        
        # Create subscription record
        subscription = Subscription(
            user_id=user_id,
            plan_id=plan_id,
            provider="stripe",
            provider_subscription_id=session['subscription'],
            status="active"
        )
        db.add(subscription)
        db.commit()
    
    return {"status": "success"}

@router.post("/webhook/paystack")
async def paystack_webhook(request: Request, db: Session = Depends(get_db)):
    """Handle Paystack webhook events"""
    payload = await request.json()
    
    # Verify Paystack signature here in production
    
    if payload['event'] == 'charge.success':
        data = payload['data']
        metadata = data['metadata']
        user_id = metadata['user_id']
        plan_id = metadata['plan_id']
        
        # Create subscription record
        subscription = Subscription(
            user_id=user_id,
            plan_id=plan_id,
            provider="paystack",
            provider_subscription_id=data['reference'],
            status="active"
        )
        db.add(subscription)
        db.commit()
    
    return {"status": "success"}
