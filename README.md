# FakeJob Detector
### AI-Powered Fake Job Posting Detection System

FakeJob Detector is a full-stack web application that uses machine learning to analyze job postings and estimate the likelihood of employment fraud. It helps users identify potentially fraudulent opportunities through model-based predictions, explainable evidence, warning signs, and safety recommendations.

This project was developed as a semester project for the Web Engineering & AI course 

## Group Members

| Name | Registration No. |
|---|---|
| Shumaim Nawazish | 243397 |
| Fiza Gul | 241413 |
| Fatima Eman | 241429 |

## Problem Statement

Online job platforms can contain fraudulent job advertisements designed to deceive applicants, collect personal information, or demand illegitimate payments. Identifying these postings manually can be difficult.

FakeJob Detector addresses this problem by applying machine learning and rule-based analysis to job posting information, helping users assess potential employment scams.

## Key Features

- **Fake Job Detection:** Uses a calibrated Linear Support Vector Machine (Linear SVM) to analyze job postings.
- **Risk Classification:** Presents Low, Uncertain, and High risk assessments.
- **Model Evidence:** Displays relevant features that contributed to the prediction.
- **Scam Warning Signs:** Identifies potentially suspicious language and common fraud indicators.
- **Safety Guidance:** Provides recommendations to help users assess suspicious job opportunities.
- **Prediction History:** Allows registered users to review previous predictions.
- **Analytics Dashboard:** Presents model evaluation and application statistics.
- **Model Documentation:** Provides model information, evaluation results, and a leaderboard.
- **Authentication and Authorization:** Includes secure authentication and role-based access.
- **Admin Panel:** Provides administrative functionality.

## Model Performance

The final selected model is a calibrated, class-balanced Linear SVM.

The following results are from the held-out test evaluation:

| Metric | Result |
|---|---:|
| Accuracy | 97.44% |
| Fraud Precision | 86.49% |
| Fraud Recall | 56.14% |
| Fraud F1-Score | 0.6809 |
| ROC-AUC | 0.9731 |
| PR-AUC | 0.7773 |

### Confusion Matrix

| | Predicted Genuine | Predicted Fraud |
|---|---:|---:|
| Actual Genuine | 3333 | 15 |
| Actual Fraud | 75 | 96 |

**Important limitation:** The model does not identify every fraudulent posting. Its held-out fraud recall is 56.14%, meaning some fraudulent postings may be classified as genuine. Predictions should be treated as decision-support information, not a guarantee that a job is legitimate or fraudulent.

## Application Screenshots

### 1. Home Page

![Home Page](screenshots/home.png)

### 2. Job Prediction Result

![Job Prediction Result](screenshots/prediction.png)

### 3. Model Metrics Dashboard

![Model Metrics Dashboard](screenshots/metrics.png)

## Technology Stack

| Component | Technologies |
|---|---|
| Frontend | Next.js, React, TypeScript, Tailwind CSS |
| Backend | Python, FastAPI, Uvicorn |
| Machine Learning | Scikit-learn, Pandas, NumPy, SciPy |
| Database | MongoDB Atlas |
| Authentication | JWT, Argon2 password hashing |
| Testing | Pytest, Vitest, React Testing Library |

## System Architecture

The application follows a frontend-backend architecture:

1. Users interact with the Next.js frontend.
2. Frontend API routes forward requests to the FastAPI backend.
3. The backend validates requests and invokes the trained machine learning pipeline.
4. The model generates a prediction and supporting evidence.
5. MongoDB Atlas stores application data, including user and prediction records.

The browser communicates with the frontend API layer rather than directly accessing the backend service.

## Repository Structure

```text
FakeJobDetection/
│
├── backend/
│   ├── app/
│   ├── pipeline/
│   ├── artifacts/
│   ├── scripts/
│   ├── tests/
│   ├── requirements.txt
│   └── .env.example
│
├── frontend/
│   ├── app/
│   ├── components/
│   ├── data/
│   │   └── artifacts/
│   ├── hooks/
│   ├── lib/
│   ├── tests/
│   ├── package.json
│   └── .env.example
│
├── .gitignore
└── README.md
```

## Prerequisites

Install the following before running the application:

- Python 3.12
- Node.js and npm
- MongoDB Atlas account and database
- Git

## Installation and Setup

### 1. Clone the Repository

```bash
git clone YOUR_REPOSITORY_URL
cd FakeJobDetection
```

Replace `YOUR_REPOSITORY_URL` with the actual GitHub repository URL.

### 2. Backend Setup

Open a terminal in the project root:

```bash
cd backend
python -m venv venv
```

Activate the virtual environment.

**Windows PowerShell:**

```powershell
.\venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Create your environment file:

```powershell
Copy-Item .env.example .env
```

Configure the required MongoDB Atlas connection, database name, JWT secret, and other backend settings in `backend/.env`.

### 3. Frontend Setup

Open another terminal in the project root:

```bash
cd frontend
npm ci
```

Create the frontend environment file:

```powershell
Copy-Item .env.example .env.local
```

Configure the backend service URL as specified in the frontend environment example.

### 4. Run the Backend

From the `backend` directory, activate the virtual environment if necessary and run:

```bash
python -m uvicorn app.main:create_app --factory --reload --host 127.0.0.1 --port 8000
```

Backend API documentation:

http://127.0.0.1:8000/docs

### 5. Run the Frontend

From the `frontend` directory:

```bash
npm run dev
```

Open the application:

http://localhost:3000

## Environment Variables and Security

Environment files are used to configure the application locally and in deployment.

The repository provides `.env.example` files containing configuration templates.

Important settings include:

**Backend**
- `MONGODB_URI`
- `MONGODB_DB`
- `JWT_SECRET`
- `JWT_ALGORITHM`
- `ACCESS_TOKEN_EXPIRE_MINUTES`
- `CORS_ORIGINS`

**Frontend**
- `BACKEND_URL`

Actual credentials and secrets must be configured privately. Never commit `.env`, `.env.local`, database credentials, JWT secrets, or private keys to GitHub.

## Testing

### Backend

From the `backend` directory:

```bash
python -m pytest -q
```

### Frontend

From the `frontend` directory:

```bash
npm test
npm run typecheck
npm run lint
npm run build
```

These commands are used to verify application tests, TypeScript correctness, code quality, and production build generation.

## Dataset and Acknowledgements

The project uses the Fake Job Postings dataset available on Kaggle:

[Real or Fake: Fake Jobposting Prediction — Kaggle](https://www.kaggle.com/datasets/shivamb/real-or-fake-fake-jobposting-prediction)

Dataset source, libraries, machine learning methods, and AI-assisted development contributions should also be acknowledged in the submitted academic report.

The raw dataset is not included in this repository. The trained model and required application artifacts are included so that the deployed application can perform predictions without downloading or retraining the dataset during normal operation.

## Deployment

The application deployment architecture uses:

- **Frontend:** Vercel
- **Backend:** Render
- **Database:** MongoDB Atlas

Deployment environment variables must be configured through the respective hosting dashboards. Do not upload local environment files.

## Security Considerations

- Passwords are hashed using Argon2.
- Authentication uses JWT-based access control.
- HTTP-only cookies are used for authentication.
- Role-based authorization protects restricted functionality.
- CORS settings control permitted frontend origins.
- Secrets and credentials are excluded from version control.

## Academic Integrity

This project implements its own data preparation, feature engineering, model training, and evaluation pipeline. Model performance figures are computed through the project's evaluation code.

Datasets, libraries, and AI-assisted development contributions are acknowledged in the academic report. Each group member is responsible for understanding and explaining the project components during the viva.

## License

No open-source license has been specified for this academic project.