# PowerShell script to deploy to GitHub
# This script will help you push your code to GitHub

Write-Host "=== GitHub Deployment Script ===" -ForegroundColor Green
Write-Host ""

# Check if we're in a git repository
if (-not (Test-Path ".git")) {
    Write-Host "Error: Not in a git repository!" -ForegroundColor Red
    exit 1
}

Write-Host "✅ Git repository found" -ForegroundColor Green

# Check git status
$gitStatus = git status --porcelain
if ($gitStatus) {
    Write-Host "⚠️  Uncommitted changes found. Committing them..." -ForegroundColor Yellow
    git add .
    git commit -m "Auto-commit before deployment"
}

Write-Host "✅ All changes committed" -ForegroundColor Green

# Get repository URL from user
Write-Host ""
Write-Host "Please create a GitHub repository first:" -ForegroundColor Cyan
Write-Host "1. Go to https://github.com/new" -ForegroundColor White
Write-Host "2. Repository name: rental-management-system" -ForegroundColor White
Write-Host "3. Make it PUBLIC (required for free Render.com)" -ForegroundColor White
Write-Host "4. DO NOT add README, .gitignore, or license" -ForegroundColor White
Write-Host "5. Click 'Create repository'" -ForegroundColor White
Write-Host ""

$repoUrl = Read-Host "Enter your GitHub repository URL (e.g., https://github.com/username/rental-management-system.git)"

if (-not $repoUrl) {
    Write-Host "Error: No repository URL provided!" -ForegroundColor Red
    exit 1
}

# Add remote origin
Write-Host "Adding remote origin..." -ForegroundColor Yellow
git remote add origin $repoUrl

# Set main branch
Write-Host "Setting main branch..." -ForegroundColor Yellow
git branch -M main

# Push to GitHub
Write-Host "Pushing to GitHub..." -ForegroundColor Yellow
git push -u origin main

if ($LASTEXITCODE -eq 0) {
    Write-Host ""
    Write-Host "🎉 SUCCESS! Code pushed to GitHub!" -ForegroundColor Green
    Write-Host ""
    Write-Host "Next steps:" -ForegroundColor Cyan
    Write-Host "1. Go to https://render.com" -ForegroundColor White
    Write-Host "2. Create new Web Service" -ForegroundColor White
    Write-Host "3. Connect your GitHub repository" -ForegroundColor White
    Write-Host "4. Set Root Directory to: license-server" -ForegroundColor White
    Write-Host "5. Build Command: pip install -r requirements.txt" -ForegroundColor White
    Write-Host "6. Start Command: gunicorn app:app" -ForegroundColor White
    Write-Host "7. Click 'Create Web Service'" -ForegroundColor White
    Write-Host ""
    Write-Host "After deployment, run: python test_your_license.py" -ForegroundColor Yellow
} else {
    Write-Host "❌ Error pushing to GitHub!" -ForegroundColor Red
    Write-Host "Please check your repository URL and try again." -ForegroundColor Red
}
