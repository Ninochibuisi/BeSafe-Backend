# BeSafe AI Backend Setup Guide

## Prerequisites

1. **Supabase Account**: Create a Supabase project at https://supabase.com
2. **Render Account**: For backend deployment at https://render.com
3. **Vercel Account**: For frontend deployment at https://vercel.com
4. **OpenAI API Key**: Get from https://platform.openai.com
5. **Stripe Account**: For payments (optional)
6. **Sentry Account**: For error monitoring (optional)

## Step 1: Supabase Setup

### 1.1 Create Supabase Project
1. Go to https://supabase.com and create a new project
2. Note down your project URL and API keys

### 1.2 Set Up Database Schema
1. Go to your Supabase project dashboard
2. Navigate to SQL Editor
3. Run the SQL from `supabase_schema.sql` to create all tables and policies

### 1.3 Configure Authentication
1. Go to Authentication > Settings
2. Configure your site URL: `https://besafe-ai.vercel.app`
3. Add redirect URLs:
   - `https://besafe-ai.vercel.app/auth/callback`
   - `https://besafe-ai.vercel.app/auth/confirm`
4. Enable email confirmations if needed

## Step 2: Environment Configuration

### 2.1 Production Environment
1. Copy `env.production.example` to `.env` in your backend directory
2. Fill in all the required values:

```bash
# Supabase Configuration
SUPABASE_URL=https://your-project-ref.supabase.co
SUPABASE_ANON_KEY=your_anon_key
SUPABASE_SERVICE_ROLE_KEY=your_service_role_key

# Database (from Supabase)
DATABASE_URL=postgresql://postgres:[YOUR-PASSWORD]@db.[YOUR-PROJECT-REF].supabase.co:5432/postgres

# Frontend (Vercel)
FRONTEND_URL=https://besafe-ai.vercel.app

# AI/LLM
OPENAI_API_KEY=your_openai_api_key

# Payments (optional)
STRIPE_SECRET_KEY=your_stripe_secret_key
PAYSTACK_SECRET_KEY=your_paystack_secret_key

# Monitoring (optional)
SENTRY_DSN=your_sentry_dsn

# Environment
ENVIRONMENT=production
DEBUG=false
```

## Step 3: Backend Deployment (Render)

### 3.1 Deploy to Render
1. Connect your GitHub repository to Render
2. Create a new Web Service
3. Configure the service:
   - **Name**: `besafe-backend`
   - **Environment**: `Python`
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `gunicorn app.main:app -w 4 -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:$PORT`
   - **Plan**: Starter ($7/month)

### 3.2 Set Environment Variables
In Render dashboard, add all environment variables from your `.env` file.

## Step 4: Frontend Configuration

### 4.1 Update Frontend Environment
Create `.env` file in your frontend root:

```bash
VITE_API_URL=https://your-backend-url.onrender.com
```

### 4.2 Deploy to Vercel
1. Connect your GitHub repository to Vercel
2. Configure the project:
   - **Framework Preset**: Vite
   - **Build Command**: `npm run build`
   - **Output Directory**: `dist`
   - **Install Command**: `npm install`

## Step 5: Testing

### 5.1 Health Check
Test your backend: `https://your-backend-url.onrender.com/health`

### 5.2 API Documentation
Access API docs: `https://your-backend-url.onrender.com/docs`

### 5.3 Test Authentication
1. Try registering a new user
2. Test login functionality
3. Verify email confirmation (if enabled)

## Step 6: Monitoring & Maintenance

### 6.1 Error Monitoring
- Set up Sentry for error tracking
- Monitor Render logs for backend issues
- Check Vercel analytics for frontend performance

### 6.2 Database Monitoring
- Monitor Supabase dashboard for database performance
- Set up alerts for high usage

### 6.3 Security
- Regularly rotate API keys
- Monitor for suspicious activity
- Keep dependencies updated

## Troubleshooting

### Common Issues

1. **CORS Errors**
   - Ensure frontend URL is in allowed origins
   - Check that `FRONTEND_URL` is set correctly

2. **Database Connection Issues**
   - Verify `DATABASE_URL` is correct
   - Check Supabase project status

3. **Authentication Issues**
   - Verify Supabase API keys
   - Check redirect URLs in Supabase Auth settings

4. **Build Failures**
   - Check Python version compatibility
   - Verify all dependencies are in `requirements.txt`

### Support
- Check Render logs for backend issues
- Monitor Vercel deployment logs for frontend issues
- Use Supabase dashboard for database issues

## Security Checklist

- [ ] All API keys are secured and not in version control
- [ ] CORS is properly configured
- [ ] Authentication is working correctly
- [ ] Database has proper RLS policies
- [ ] HTTPS is enabled everywhere
- [ ] Error messages don't expose sensitive information
- [ ] Rate limiting is in place
- [ ] Monitoring and alerting is set up
