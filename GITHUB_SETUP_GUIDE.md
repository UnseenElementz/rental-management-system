# GitHub Setup Guide for License Server Deployment

## Step 1: Create GitHub Repository

1. Go to [GitHub.com](https://github.com) and log in
2. Click the "+" button in the top right corner
3. Select "New repository"
4. Repository name: `rental-management-system` (or any name you prefer)
5. Description: "Complete rental management system with license server"
6. Make sure it's **Public** (required for free Render.com deployment)
7. **DO NOT** check "Add a README file" (we already have files)
8. **DO NOT** check "Add .gitignore" (we'll add one if needed)
9. Click "Create repository"

## Step 2: Get Repository URL

After creating the repository, GitHub will show you a page with setup instructions. Look for a section that says:

```
…or push an existing repository from the command line
```

Copy the URL that looks like:
```
https://github.com/YOUR_USERNAME/rental-management-system.git
```

## Step 3: Run These Commands

Once you have the repository URL, run these commands in your terminal:

```bash
git remote add origin https://github.com/YOUR_USERNAME/rental-management-system.git
git branch -M main
git push -u origin main
```

Replace `YOUR_USERNAME` with your actual GitHub username.

## Step 4: Connect to Render.com

1. Go to [Render.com](https://render.com) and log in
2. Click "New" → "Web Service"
3. Connect your GitHub account
4. Select your `rental-management-system` repository
5. Configure:
   - **Name**: `license-server`
   - **Root Directory**: `license-server`
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `gunicorn app:app`
6. Click "Create Web Service"

## Step 5: Test the Deployment

After deployment completes, run:
```bash
python test_your_license.py
```

This will test your fixed license server!

## Alternative: Manual Deploy

If you already have the service on Render.com:
1. Go to your existing "license-server" service
2. Click "Manual Deploy" or "Redeploy"
3. It should automatically use the latest code from your repository
