# Quality Control & Dashboards for Insulation Teams

## Overview
A comprehensive web application for tracking quality inspections of insulation work, rating employees, and visualizing performance in real-time.

## Tech Stack
- **Backend**: Python Flask
- **Database**: SQLite with SQLAlchemy ORM
- **Frontend**: HTML/Jinja2 templates with TailwindCSS (CDN)
- **Charts**: Chart.js for data visualization
- **Authentication**: Flask-Login with role-based access control

## Project Structure
```
├── app.py              # Main Flask application with all routes and models
├── templates/          # Jinja2 HTML templates
│   ├── base.html       # Base template with sidebar navigation
│   ├── login.html      # Login page
│   ├── dashboard.html  # Main dashboard with stats and charts
│   ├── leaderboard.html    # Worker rankings
│   ├── team_analysis.html  # Team combination analysis
│   ├── admin/          # Admin-only pages
│   │   ├── users.html, add_user.html, edit_user.html
│   │   └── questions.html, add_question.html, edit_question.html
│   ├── planner/        # Planner pages
│   │   └── customers.html (with CSV import)
│   └── inspector/      # Inspector pages
│       ├── tasks.html
│       └── inspect.html (dynamic inspection form)
└── instance/           # SQLite database (auto-created)
```

## Database Models
1. **User**: username, password_hash, role (admin/planner/inspector/worker), full_name, photo_url
2. **Customer**: name, address, status (pending/assigned/inspected), assigned_inspector_id
3. **Question**: text, type (scale_1_10/boolean/text), weight, is_active
4. **Inspection**: customer_id, inspector_id, date_created, total_score
5. **InspectionTeam**: Links multiple workers to a single inspection
6. **Answer**: inspection_id, question_id, score_value, text_value

## User Roles
- **Admin**: Full access - manage users, questions, view everything
- **Planner (Gerda)**: Manage customers, import CSV, assign inspectors
- **Inspector**: View assigned tasks, complete inspections with worker selection
- **Worker**: View leaderboard only

## Demo Accounts
| Role | Username | Password | Name |
|------|----------|----------|------|
| Admin | admin | admin123 | Administrator |
| Planner | gerda | gerda123 | Gerda Planner |
| Inspector | inspector1 | inspect123 | Jan de Vries |
| Inspector | inspector2 | inspect123 | Pieter Bakker |
| Worker | worker_a | worker123 | Marco Jansen |
| Worker | worker_b | worker123 | Thomas van Dijk |
| Worker | worker_c | worker123 | Erik Visser |
| Worker | worker_d | worker123 | Kees de Boer |
| Worker | worker_e | worker123 | Willem Smit |
| Worker | worker_f | worker123 | Henk Mulder |

## Seed Data
The application comes pre-loaded with:
- 6 workers with Dutch names
- 10 completed inspections with varying scores
- 5 pending customers (ready to be assigned)
- 5 inspection questions (Dutch)
- Team combinations for leaderboard and analysis

## Key Features
- Role-based access control
- CSV import for bulk customer upload
- Dynamic inspection forms based on active questions
- Multi-worker selection per inspection
- Weighted scoring system
- Real-time dashboards with Chart.js
- Worker leaderboard with rankings
- Team combination performance analysis

## Running the Application
```bash
python app.py
```
The application runs on http://0.0.0.0:5000

## Recent Changes
- December 22, 2025: Added 6 workers and 10 completed inspections with Dutch names and realistic scores
- December 22, 2025: Initial implementation with all core features
