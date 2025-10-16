
title: LLM Code Deployment API Endpoint
emoji: 🤖
colorFrom: green
colorTo: indigo
sdk: docker
sdk_version: '1.0'
app_file: app.py
app_port: 7860

LLM Code Deployment API Endpoint

This is an automated API endpoint built for tds the "LLM Code Deployment" project. It is designed to receive a JSON brief, use the Gemini API to generate a web application, commit it to GitHub, enable GitHub Pages, and notify an evaluation server.

Deployment Command: The application is started using Gunicorn to expose the Flask API on port 7860, as required by the Hugging Face Spaces environment.

Endpoints:

POST /api/build: Receives the task JSON (brief, checks, attachments) and initiates the asynchronous build/deploy process.
Secrets: This application requires the following repository secrets to be set in the Hugging Face Space settings:

MY_APP_SECRET

GEMINI_API_KEY

GITHUB_TOKEN

GITHUB_USERNAME