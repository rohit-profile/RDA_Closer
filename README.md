
# Gap Closure Report Generator

A Python Flask-based web application to create professional Gap Closure Reports in PowerPoint (PPTX) and PDF formats using Before and After photos.

Live Link ---->  https://rda-closer.onrender.com

## Features

- Upload Before and After photos.
- Upload photos using ZIP files or folders.
- Automatic photo scanning and classification.
- OCR-based number detection from uploaded images.
- Review and correct detected numbers manually.
- Validate photo numbers and identify duplicates.
- Generate professional PowerPoint reports.
- Generate PDF reports.
- Preview reports before downloading.
- Customize report title, heading, date, auditor and location.
- Customize page size, layout, colors and photo fitting.
- Easy-to-use web interface.

## Project Structure

```text
GapClosureReport/
│
├── app.py
├── report.py
├── requirements.txt
├── render.yaml
├── README.md
├── .gitignore
│
├── templates/
│   └── index.html
│
├── static/
│   ├── style.css
│   ├── app.js
│   └── logo.png
│
├── uploads/
└── output/
```

## Technologies Used

- Python
- Flask
- HTML5
- CSS3
- JavaScript
- Pillow
- Pytesseract OCR
- Python-PPTX
- ReportLab

## Installation (Local Setup)

### 1. Clone the Repository

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
```

### 2. Open Project Folder

```bash
cd GapClosureReport
```

### 3. Create Virtual Environment

```bash
python -m venv venv
```

Activate on Windows:

```bash
venv\Scripts\activate
```

Activate on Linux/macOS:

```bash
source venv/bin/activate
```

### 4. Install Dependencies

```bash
pip install -r requirements.txt
```

### 5. Run Application

```bash
python app.py
```

### 6. Open in Browser

```text
http://127.0.0.1:5000
```

## OCR Setup

This application uses Tesseract OCR through Pytesseract for automatic number detection.

Install the Tesseract OCR engine separately on your system and make sure it is available in the system PATH.

Note: Installing `pytesseract` through requirements.txt alone does not install the Tesseract OCR engine.

## Deployment on Render

1. Push your project to GitHub.
2. Log in to [Render](https://render.com/).
3. Select **New → Web Service**.
4. Connect your GitHub repository.
5. Configure the deployment:

| Setting | Value |
|---|---|
| Environment | Python |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `gunicorn app:app` |

6. Click **Deploy**.

Note: Tesseract OCR must also be installed on Render. A Docker-based deployment can be used to install the system OCR engine.

## Git Commands

```bash
git init
git add .
git commit -m "Initial commit"
git branch -M main
git remote add origin YOUR_GITHUB_REPOSITORY_URL
git push -u origin main
```

## Important Notes

- Keep your requirements.txt updated.
- Do not upload virtual environments to GitHub.
- Do not upload confidential photos or reports.
- Configure persistent storage if uploaded files need to survive Render restarts.
- Keep secret keys and credentials in environment variables.

## License

This project is currently provided for personal and internal business use.
