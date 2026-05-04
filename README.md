# Science & Hypertrophy (S&H) Training App

> **Smart Approach, Inevitable Growth. A coach in your pocket.**

## Overview
The Science & Hypertrophy (S&H) Training App is a robust web application engineered to replace static workout routines with a dynamic, adaptive training engine. Designed for both dedicated athletes and managing coaches, the platform meticulously tracks performance data—specifically prioritizing heavy compound movements like the bench press, deadlift, and squat—and uses that historical execution to drive continuous strength and hypertrophy gains. 

## Key Features
*   **Role-Based Dashboards:** Distinct functional boundaries for Athletes (focused on session logging and progress tracking) and Coaches/Admins (focused on program design and user management).
*   **The Adaptive Loop:** An intelligent backend architecture that links logged `TrainingSessions` with systemic `Adjustments`, allowing routines to evolve dynamically based on real-world execution.
*   **Granular Performance Tracking:** Captures highly specific workout metrics, including exact sets, reps, and loads (kg), ensuring every piece of data is recorded and analyzed for progress reports.
*   **Structured Program Delivery:** Coaches can build and assign comprehensive macro-programs composed of targeted individual exercises, giving users a clear, guided path to their physical goals.

---

## System Architecture & Design Documentation

### 1. User Interactions (Use Case)
The system is built around two primary actors to ensure a streamlined experience for both receiving training and managing the underlying engine:
*   **The Athlete:** The end-user executing the training. They can view assigned programs, log daily training sessions (inputting sets, reps, weight), and track their progress over time.
*   **The Admin / Coach:** The system manager. They handle onboarding athletes, creating structured training programs, viewing athlete progress reports, and applying necessary adjustments to ensure optimal growth.

### 2. Data Structure (Class Architecture)
The backend database schema defines how core models interact to power the application:
*   **Authentication & Profiles (`User` & `Athlete`):** Separates core secure authentication credentials from application-specific profile data using a 1-to-1 relationship.
*   **The Training Engine (`Program` & `Exercise`):** A `Program` is strictly composed of specific `Exercises`, storing the quantitative targets (sets, reps, load) needed for hypertrophy.
*   **Execution & Tracking (`TrainingSession`):** The transactional core. Athletes log these sessions, which are directly based on their assigned `Program`.
*   **The Adaptive Loop (`Adjustment`):** Records specific modifications applied to a `TrainingSession` by a coach or the system logic, allowing the routine to evolve based on performance history.

### 3. Execution Flow (Sequence Diagram)
The platform maps out precise dynamic lifecycles for core processes, such as logging a session:
1.  **Form Request (GET):** The browser sends a GET request through the URL Router to the view, returning an empty session form.
2.  **Data Validation (POST):** Upon submission, the view validates the input data securely.
3.  **Database Operations:** The backend creates a new `TrainingSession` record and automatically triggers a recalculation of the athlete's progress metrics.
4.  **User Redirection:** The backend redirects the browser to the main dashboard, displaying the newly updated session stats.

---

## Tech Stack
*   **Backend:** Python, Django
*   **Database:** SQL 
*   **Frontend:** HTML, CSS, JavaScript (Django Templates)

---

## Local Setup & Installation

To run this project locally, follow these steps:

**1. Clone the repository**
```bash
git clone https://github.com/sherzodchulliyev/SH-Training-App.git
cd SH-Training-App
```

**2. Set up a virtual environment**
```bash
python -m venv venv
source venv/bin/activate  # On Windows use `venv\Scripts\activate`
```

**3. Install dependencies**
```bash
pip install -r requirements.txt
```

**4. Apply database migrations**
```bash
python manage.py makemigrations
python manage.py migrate
```

**5. Create a superuser (Coach/Admin access)**
```bash
python manage.py createsuperuser
```

**6. Run the development server**
```bash
python manage.py runserver
```
Navigate to `[http://127.0.0.1:8000/](http://127.0.0.1:8000/)` in your browser to view the application.
