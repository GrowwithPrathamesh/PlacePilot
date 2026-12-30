# PlacePilot – AI Placement Coach

<p align="center">
  <strong>Bridging the Gap Between Student Skills and Career Opportunities.</strong>
</p>

<p align="center">
  An AI-powered Training & Placement Support Platform for Colleges.
</p>

---

## About the Project

**PlacePilot** is an AI-powered Training and Placement Support Platform designed to help students understand their skills, identify areas for improvement, and prepare for career opportunities.

The platform provides personalized skill-gap analysis, career roadmaps, practice assessments, mock interviews, resume analysis, GitHub project reviews, placement readiness scores, and company eligibility checks.

It also enables Training and Placement Officers (TPOs), faculty members, and administrators to monitor student progress and access batch-level insights while maintaining student privacy and control over shared information.

### Key Objectives

- Identify students' skill gaps and improvement areas.
- Provide personalized learning and career roadmaps.
- Evaluate placement readiness through assessments.
- Support interview and resume preparation.
- Help students understand company-specific eligibility requirements.
- Provide meaningful placement insights to colleges.

## Key Features

### Student Module
- Personalized skill-gap analysis.
- Career and learning roadmap.
- Practice tests and assessments.
- AI-assisted mock interview feedback.
- Resume analysis and review.
- GitHub project review.
- Placement readiness score.
- Company eligibility checks.
- Privacy controls for sharing personal information.

### TPO Module
- Batch-level student performance insights.
- Placement readiness monitoring.
- Company drive management.
- Student eligibility overview.
- Placement-related data and analytics.

### Faculty Module
- Assigned batch monitoring.
- Student progress insights.
- Skill development tracking.
- Academic and placement preparation support.

### Admin Module
- User registration and approval management.
- Institution and department management.
- Batch and faculty assignment.
- Platform master data management.
- Centralized platform administration.

## Technology Stack

| Category | Technologies |
|---|---|
| Frontend | HTML5, CSS3, Vanilla JavaScript (ES6 Modules) |
| Charts | Chart.js |
| Backend | Python, Django 5.2 |
| API | Django REST Framework |
| Database | SQLite |
| AI Integration | Google Gemini (Optional) |
| Resume Processing | PyMuPDF |
| Environment | Python 3.10+ |

## Project Structure

```text
PlacePilot/
│
├── ai_services/       # AI providers, prompts and offline fallbacks
├── apps/              # Django application modules
│   ├── accounts/
│   ├── students/
│   ├── skills/
│   ├── roadmap/
│   ├── assessments/
│   ├── companies/
│   ├── placements/
│   ├── interviews/
│   ├── readiness/
│   ├── privacy/
│   ├── training/
│   ├── projects/
│   └── core/
│
├── config/            # Django project configuration
├── media/             # Private uploaded files
├── static/
│   ├── css/
│   ├── js/
│   └── img/
│
├── templates/         # HTML templates
├── tests/             # Automated tests
│
├── .env.example       # Environment configuration template
├── .gitignore
├── manage.py
├── requirements.txt
├── README.md
└── run.ps1            # Windows setup and startup script
```

## Getting Started

This repository contains the **Local Development Version** of PlacePilot, powered by Django and SQLite.

### Prerequisites

Before running the project, make sure you have:

- Windows 10 or Windows 11.
- Python 3.10 or newer.
- Visual Studio Code (recommended).
- Git (optional).

### 1. Clone the Repository

```bash
git clone <YOUR_GITHUB_REPOSITORY_URL>
cd PlacePilot
```

### 2. Create a Virtual Environment

```powershell
python -m venv venv
```

Activate it:

```powershell
.\venv\Scripts\Activate.ps1
```

### 3. Install Dependencies

```powershell
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create your local `.env` file:

```powershell
Copy-Item .env.example .env
```

Update the environment variables in `.env` as required.

### 5. Apply Database Migrations

```powershell
python manage.py migrate
```

### 6. Initialize the Platform

```powershell
python manage.py setup_platform
```

This initializes the platform's master data and creates the first Admin account using the credentials configured in `.env`.

### 7. Start the Development Server

```powershell
python manage.py runserver
```

Open the application:

**http://127.0.0.1:8000/**

Log in using the Admin credentials configured in your `.env` file.

## Quick Start – Windows

For a simplified setup, use the included PowerShell script:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\run.ps1
```

The script provides a one-command setup and startup workflow.

## Environment Configuration

The project uses environment variables for local configuration.

| Variable | Description |
|---|---|
| `APP_ENV` | Application environment (`local`) |
| `DATABASE_URL` | SQLite database connection |
| `ADMIN_EMAIL` | Initial Admin email |
| `ADMIN_PASSWORD` | Initial Admin password |
| `GEMINI_API_KEY` | Optional Google Gemini API key |
| `MAX_RESUME_MB` | Maximum resume upload size |
| `MAX_RESUME_PAGES` | Maximum resume PDF pages |

### Google Gemini Integration

PlacePilot supports optional Google Gemini integration for AI-assisted features.

Get an API key from:

https://aistudio.google.com/app/apikey

Add it to your `.env` file:

```env
GEMINI_API_KEY=your_gemini_api_key
```

**Note:** PlacePilot can operate without a Gemini API key. Supported offline fallback mechanisms provide basic resume analysis and interview feedback.

## First-Time Platform Setup

After starting the application:

1. Register users through the Register page. The Admin account is created during platform initialization.
2. Newly registered accounts remain in Pending status until approved by the Admin.
3. The Admin can approve users through **Admin → Users**.
4. Configure departments and batches through **Admin → Institution**.
5. Assign faculty members to their respective batches.
6. Students can follow the Getting Started checklist on My Profile.
7. TPOs can create and manage company placement drives.

## Running Tests

Run the automated test suite:

```powershell
python manage.py test
```

The test suite covers key application workflows, including:

- Authentication and registration.
- User approval and role-based permissions.
- Logout and back-button security.
- CSRF protection.
- File upload validation.
- Rate limiting.
- Search APIs.
- Main platform workflows.

## Security & Privacy

PlacePilot incorporates security and privacy considerations such as:

- Role-based access control.
- User approval workflows.
- CSRF protection.
- Resume upload validation.
- Private resume storage.
- Login rate limiting.
- Session and logout security.
- Student-controlled information sharing.

## Troubleshooting

**PowerShell script execution error**

If PowerShell blocks script execution, run:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

Then execute:

```powershell
.\run.ps1
```

**Database initialization issue**

For a fresh local development database, you can recreate the SQLite database and initialize it again:

```powershell
python manage.py migrate
python manage.py setup_platform
```

**Important:** Deleting `db.sqlite3` will remove existing local database records. Back up your database before recreating it.

**Login rate limiting**

Login attempts are limited to 10 attempts per minute.

## Deployment

This repository is intended for local development using SQLite.

For online deployment, a separate production package is maintained:

**PlacePilot – Production (Render + Supabase)**

The production version uses Django with Supabase PostgreSQL and is configured for deployment on Render.

## Project Information

| Detail | Information |
|---|---|
| Project | PlacePilot – AI Placement Coach |
| Category | AI / EdTech / Career Development |
| Project Type | Training & Placement Support Platform |
| Hackathon | PRPCEM Hackathon 27 |
| Problem Statement | PS-03 |
| Team | Team Vectra |
| Version | Local Development – SQLite |

---

<p align="center">
  <strong>PlacePilot</strong><br/>
  Identify Your Skill Gaps. Build Your Career Path.
</p>

<p align="center">
  Made with dedication to make students more career-ready.
</p>