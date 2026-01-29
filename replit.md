# Quality Control & Dashboards for Wijk Isolatie

## Overview
A comprehensive web application for tracking quality inspections of insulation work, rating employees, and visualizing performance in real-time. Built for Wijk Isolatie insulation teams with Dutch language interface and company branding.

## Tech Stack
- **Backend**: Python Flask with PostgreSQL (via SQLAlchemy ORM)
- **Database**: Replit PostgreSQL (persistent across deployments)
- **Frontend**: HTML/Jinja2 templates with TailwindCSS (CDN)
- **Charts**: Chart.js for data visualization
- **Authentication**: Flask-Login with role-based access control
- **File Storage**: Replit Object Storage for photo uploads

## Project Structure
```
├── app.py              # Main Flask application with all routes and models
├── templates/          # Jinja2 HTML templates
│   ├── base.html       # Base template with sidebar navigation (Wijk Isolatie branding)
│   ├── login.html      # Login page
│   ├── dashboard.html  # Main dashboard with stats and charts
│   ├── leaderboard.html    # Worker rankings
│   ├── team_analysis.html  # Team combination analysis
│   ├── incentive_race.html # Live incentive race visualization
│   ├── admin/          # Admin-only pages
│   │   ├── users.html, add_user.html, edit_user.html
│   │   ├── questions.html (category tabs), add_question.html, edit_question.html
│   │   └── incentives.html, add_incentive.html, edit_incentive.html
│   ├── planner/        # Planner pages
│   │   └── customers.html (with CSV import)
│   └── inspector/      # Inspector pages
│       ├── tasks.html
│       ├── inspect.html (dynamic inspection form with theme selection)
│       └── view_inspection.html (detailed inspection view)
└── static/             # Static assets
    └── logo-wijk-isolatie.png
```

## Database Models
1. **User**: username, password_hash, role (admin/planner/inspector/worker), full_name, photo_url
2. **Customer**: name, address, phone, email, notes, status (pending/assigned/inspected), assigned_inspector_id
3. **QuestionCategory**: name, display_order (themes: Algemeen, Voegwerken, Bodemisolatie, Dakisolatie, Vloerisolatie, Spouwisolatie, Timmerwerken)
4. **Question**: text, type (scale_1_10/boolean/text), weight, is_active, category_id, display_order
5. **Inspection**: customer_id, inspector_id, date_created, total_score
6. **InspectionTeam**: Links multiple workers to a single inspection
7. **Answer**: inspection_id, question_id, score_value, text_value, comment
8. **InspectionPhoto**: inspection_id, object_path, original_name (legacy inspection-level photos)
9. **AnswerPhoto**: answer_id, object_path, original_name (per-question photos)
10. **Incentive**: name, description, prize, start_date, end_date, is_active
11. **IncentiveQuestion**: incentive_id, question_id, min_score, points_awarded
12. **IncentivePoint**: incentive_id, worker_id, answer_id, points (unique constraint prevents duplicates)

## User Roles
- **Admin**: Full access - manage users, questions, incentives, view everything
- **Planner (Gerda)**: Manage customers, import CSV, assign inspectors
- **Inspector**: View assigned tasks, complete inspections with theme and worker selection
- **Worker**: View leaderboard and incentive races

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
The application comes pre-loaded with (disable with DISABLE_SEED=true):
- 6 workers with Dutch names
- 10 completed inspections with varying scores
- 5 pending customers (ready to be assigned)
- 5 inspection questions (Dutch)
- 7 question categories/themes
- Team combinations for leaderboard and analysis

## Key Features
- Role-based access control
- CSV import for bulk customer upload
- **Themed inspections**: Inspectors select applicable themes (categories) for each job
- **Per-question features**: Score (1-10), optional comment, and photo uploads for each question
- Questions organized by category in admin interface with tabs
- Multi-worker selection per inspection
- Weighted scoring system
- Real-time dashboards with Chart.js
- Worker leaderboard with rankings
- Team combination performance analysis
- Wijk Isolatie branding (green #9bc53d, custom logo)

## Incentive Module
Admin can create incentive competitions to motivate workers:
1. **Create incentive**: Name, prize description, start/end dates
2. **Select questions**: Choose which questions count toward the incentive
3. **Configure scoring**: Per question: minimum score threshold (1-10) and points awarded (+/- for bonuses/penalties)
4. **Automatic tracking**: Points auto-calculated when inspections are submitted
5. **Race visualization**: Dark-themed race page shows live standings with progress bars

### Incentive Flow
1. Admin creates incentive with date range
2. Admin selects questions from categories and sets min score + points per question
3. Inspectors complete inspections as normal
4. System automatically awards points to workers when scores meet thresholds
5. Race page shows live standings ordered by total points

## Inspection Flow
1. Inspector sees assigned tasks
2. Clicks "Start Inspectie" for a customer
3. Selects which themes/categories apply to this job
4. For each question in selected themes: gives score (1-10), adds optional comment, uploads photos
5. Selects team members who worked on the job
6. Submits inspection - score is calculated with weighted average
7. System calculates incentive points for active incentives
8. View inspection shows all answers with comments and photos organized by theme

## Running the Application
```bash
python app.py
```
The application runs on http://0.0.0.0:5000

## Environment Variables
- `DATABASE_URL`: PostgreSQL connection string (auto-configured on Replit)
- `DEFAULT_OBJECT_STORAGE_BUCKET_ID`: Object storage for photos
- `DISABLE_SEED`: Set to "true" to prevent demo data seeding on production

## Recent Changes
- January 29, 2026: Added incentive module with race visualization and automatic point tracking
- January 22, 2026: Added themed question categories and per-question comments/photos
- January 22, 2026: Reorganized admin questions with category tabs
- December 22, 2025: Added 6 workers and 10 completed inspections with Dutch names and realistic scores
- December 22, 2025: Initial implementation with all core features
