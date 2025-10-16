# app.py (with Revise logic)

import os
import threading
import time
import requests
import logging
import base64 # <-- NEW: Needed to decode file content from GitHub
from flask import Flask, request, jsonify
from dotenv import load_dotenv
import google.generativeai as genai
from github import Github, GithubException, Auth

# --- Logging Setup (Unchanged) ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# --- Load Env and Flask App (Unchanged) ---
load_dotenv()
app = Flask(__name__)

# --- CONFIGURATION and CLIENTS (Unchanged) ---
MY_SECRET = os.environ.get("MY_APP_SECRET", "a-very-secure-python-secret")
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")
LLM_MODEL = "models/gemini-pro-latest"
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN")
GITHUB_USERNAME = os.environ.get("GITHUB_USERNAME")

if not all([GEMINI_API_KEY, GITHUB_TOKEN, GITHUB_USERNAME]):
    raise ValueError("One or more required environment variables are not set.")

genai.configure(api_key=GEMINI_API_KEY)
auth = Auth.Token(GITHUB_TOKEN)
g = Github(auth=auth)

# --- HELPER FUNCTIONS (Mostly unchanged) ---
# --- ADD THIS NEW FUNCTION ---

def generate_readme_with_llm(brief, html_code):
    """
    Uses the Gemini API to generate a professional README.md file.
    """
    logging.info("Generating README.md content with LLM...")
    
    prompt = f"""
    You are an expert technical writer. Your task is to create a professional README.md file for a new web application.

    **The Application's Brief:**
    {brief}

    **The Application's Full HTML Code:**
    ```html
    {html_code}
    ```

    Based on the brief and the code, generate a complete README.md file.
    The README must be well-structured and include the following sections in Markdown format:
    - A main title (e.g., `# Project Name`).
    - **Summary:** A short paragraph explaining what the application does.
    - **Setup:** A brief section explaining how to get the project running (e.g., "This is a static HTML file. Simply open `index.html` in your browser.").
    - **Usage:** A short explanation of how to use the application.
    - **Code Explanation:** A brief overview of the code's structure (e.g., "The HTML file contains embedded CSS for styling and JavaScript for handling user interactions.").
    - **License:** A mention that the project is licensed under the MIT License.

    Produce only the raw Markdown content for the README.md file. Do not include any other explanatory text.
    """
    
    try:
        model = genai.GenerativeModel(LLM_MODEL)
        response = model.generate_content(prompt)
        # Clean up potential markdown backticks from the response itself
        return response.text.replace("```markdown", "").replace("```", "").strip()
    except Exception as e:
        logging.error(f"An error occurred during README generation: {e}")
        return None


# --- REPLACE THIS FUNCTION ---

def generate_code_with_llm(brief, checks, existing_code=None, attachments=None):
    logging.info("--- ENTERING generate_code_with_llm ---")
    
    attachments_content = ""
    if attachments:
        attachments_content += "\n\n**Attachments:**\n"
        for filename, content in attachments.items():
            attachments_content += f"--- START OF {filename} ---\n{content}\n--- END OF {filename} ---\n"

    if existing_code:
        prompt = f"""
        You are an expert web developer. A user wants to update their existing webpage.
        **New Requirement / Brief:**
        {brief}
        {attachments_content}
        **Modify the following HTML code to implement this change.** Return only the complete, updated HTML code.
        **Existing HTML Code:**
        ```html
        {existing_code}
        ```
        """
    else:
        prompt = f"""
        You are an expert web developer. Your task is to build a single-page web application based on the provided brief and attachments.
        **The Brief:**
        {brief}
        {attachments_content}
        **Requirements:**
        - You must generate a single, complete `index.html` file with embedded CSS and JavaScript.
        - If attachments are provided, their content must be used as specified in the brief.
        Produce only the raw HTML code.
        """

    logging.info("Prompt constructed. Preparing to call Gemini API...")
    try:
        model = genai.GenerativeModel(LLM_MODEL)
        logging.info("Model initialized. Calling generate_content with a 60-second timeout...")
        
        # THIS IS THE KEY CHANGE: Adding a timeout
        response = model.generate_content(
            prompt,
            request_options={"timeout": 60} 
        )
        
        logging.info("Gemini API call returned successfully.")
        return response.text
    except Exception as e:
        # This will now catch the timeout error if it occurs
        logging.error(f"An error occurred within the Gemini API call: {e}", exc_info=True)
        return None
# (deploy_to_github, enable_and_wait_for_pages, and notify_evaluation_server are unchanged)
def deploy_to_github(task_id, brief, html_code):
    """
    Creates a new GitHub repo, generates a README, and uploads the initial files.
    This function assumes the repository does not already exist.
    """
    repo_name = f"project-{task_id}"
    logging.info(f"Starting GitHub deployment for new repository: {repo_name}")
    try:
        user = g.get_user()
        
        # Step 1: Create the new public repository directly.
        logging.info(f"Creating new public repository: {repo_name}")
        repo = user.create_repo(repo_name, private=False)

        # Step 2: Generate the professional README content.
        readme_content = generate_readme_with_llm(brief, html_code)
        if not readme_content:
            logging.error("Failed to generate README.md content. Using a basic version.")
            readme_content = f"# {repo_name}\n\n{brief}"

        # Step 3: Create the LICENSE file. (***MODIFICATION HERE***)
        # NOTE: You MUST replace the content below with the actual, full MIT License text.
        current_year = time.strftime("%Y")
        mit_license_text = f"""
MIT License

Copyright (c) {current_year} [Your Full Name or Organization]

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
        """.strip()
        
        # Step 4: Create all files in the new repository.
        repo.create_file("LICENSE", "feat: Add MIT License", mit_license_text, branch="main")
        repo.create_file("README.md", "feat: Add detailed README", readme_content, branch="main")
        repo.create_file("index.html", "feat: Add initial application code", html_code, branch="main")
        
        logging.info("Successfully created repo and pushed initial files.")
        return repo
        
    except GithubException as e:
        if e.status == 422 and "name already exists" in str(e.data):
            logging.error(f"Repository '{repo_name}' already exists. Round 1 should only be run once per task.")
            return None
        logging.error(f"An unexpected GitHub error occurred during repo creation: {e}")
        return None
    except Exception as e:
        logging.error(f"An error occurred during GitHub deployment: {e}")
        return None
def enable_and_wait_for_pages(repo):
    """
    Enables GitHub Pages by making a direct API call and waits for the deployment.
    """
    pages_url = f"https://{GITHUB_USERNAME}.github.io/{repo.name}/"
    logging.info(f"Enabling GitHub Pages. Expected URL: {pages_url}")

    try:
        # We must make a manual POST request to the correct API endpoint
        # See GitHub Docs: https://docs.github.com/en/rest/pages/pages#create-a-github-pages-site
        endpoint = f"https://api.github.com/repos/{GITHUB_USERNAME}/{repo.name}/pages"
        
        headers = {
            "Authorization": f"token {GITHUB_TOKEN}",
            "Accept": "application/vnd.github.v3+json"
        }
        
        payload = {
            "source": {
                "branch": "main",
                "path": "/"
            }
        }

        response = requests.post(endpoint, headers=headers, json=payload)

        # Check the response from the GitHub API
        if response.status_code == 201: # 201 means "Created"
            logging.info("GitHub Pages enabled successfully via API.")
        else:
            logging.error(f"Failed to enable GitHub Pages. API responded with {response.status_code}: {response.text}")
            return None

        # Now, we must wait for the site to become available.
        max_wait_time = 180  # Wait for a maximum of 3 minutes (can take a while)
        start_time = time.time()
        
        while time.time() - start_time < max_wait_time:
            try:
                # Use a HEAD request as it's lighter than GET
                res = requests.head(pages_url, timeout=10)
                if res.status_code == 200:
                    logging.info(f"Success! GitHub Pages is live at: {pages_url}")
                    return pages_url
            except requests.RequestException:
                pass
            logging.info("Waiting for GitHub Pages to deploy...")
            time.sleep(15) # Check every 15 seconds

        logging.error("GitHub Pages did not become available in time.")
        return None

    except Exception as e:
        logging.error(f"A critical error occurred while enabling GitHub Pages: {e}", exc_info=True)
        return None
        
def notify_evaluation_server(request_data, repo, pages_url):
    evaluation_url = request_data.get("evaluation_url")
    if not evaluation_url: 
        logging.error("Evaluation URL is missing from the request data.")
        return False

    main_branch = repo.get_branch("main")
    commit_sha = main_branch.commit.sha
    payload = { 
        "email": request_data.get("email"), 
        "task": request_data.get("task"), 
        "round": request_data.get("round"), 
        "nonce": request_data.get("nonce"), 
        "repo_url": repo.html_url, 
        "commit_sha": commit_sha, 
        "pages_url": pages_url 
    }
    
    # ***MODIFICATION HERE: Exponential Backoff Retry Logic***
    max_retries = 6  # Allows up to 6 retries (1s, 2s, 4s, 8s, 16s, 32s)
    delay = 1  # Initial delay
    
    for attempt in range(max_retries):
        logging.info(f"Sending notification to: {evaluation_url} (Attempt {attempt + 1}/{max_retries})")
        try:
            response = requests.post(evaluation_url, json=payload, timeout=15)
            
            if response.status_code == 200:
                logging.info("Successfully notified evaluation server.")
                return True
            else:
                logging.warning(f"Evaluation server returned non-200 status: {response.status_code}. Retrying...")

        except requests.RequestException as e:
            logging.error(f"Error sending notification (Attempt {attempt + 1}): {e}. Retrying...")

        # If this was the last attempt, break and fail
        if attempt == max_retries - 1:
            logging.error("Failed to notify evaluation server after all retries.")
            break
        
        # Wait for the calculated delay before the next attempt
        time.sleep(delay)
        
        # Double the delay for the next attempt (exponential backoff)
        delay *= 2 

    return False

# --- NEW: LOGIC FOR ROUND 2 (REVISE) ---

def handle_revise_logic(request_data):
    task = request_data.get('task')
    brief = request_data.get('brief')
    checks = request_data.get('checks', [])
    repo_name = f"project-{task}"

    logging.info(f"--- Starting Revise Process for Task: {task} ---")

    try:
        # 1. Get the existing repository and code
        user = g.get_user()
        repo = user.get_repo(repo_name)
        html_contents = repo.get_contents("index.html", ref="main")
        existing_code = base64.b64decode(html_contents.content).decode("utf-8")
        logging.info("Successfully fetched existing code from index.html.")

        # 2. Use LLM to generate the MODIFIED code
        updated_code = generate_code_with_llm(brief, checks, existing_code=existing_code)
        if not updated_code: return
        updated_code = updated_code.replace("```html", "").replace("```", "").strip()

        # 3. Use LLM to generate the UPDATED README
        updated_readme = generate_readme_with_llm(brief, updated_code)
        if not updated_readme:
            logging.error("Failed to generate updated README.md. It will not be changed.")
        else:
            # Update the README.md file in the repository
            readme_contents = repo.get_contents("README.md", ref="main")
            logging.info("Updating README.md in the GitHub repository...")
            repo.update_file(
                readme_contents.path,
                "docs: Update README for round 2 changes",
                updated_readme,
                readme_contents.sha,
                branch="main"
            )

        # 4. Update the index.html file in the repository
        logging.info("Updating index.html in the GitHub repository...")
        repo.update_file(
            html_contents.path,
            "feat: Update application based on round 2 brief",
            updated_code,
            html_contents.sha,
            branch="main"
        )
        logging.info("Successfully updated application files.")

        # 5. Wait and notify
        logging.info("Waiting for GitHub Pages to redeploy the changes...")
        time.sleep(60)
        pages_url = f"https://{GITHUB_USERNAME}.github.io/{repo.name}/"
        notify_evaluation_server(request_data, repo, pages_url)
        
        logging.info(f"--- Finished Revise Process for Task: {task} ---")

    except Exception as e:
        logging.error(f"A critical error occurred in the revise thread: {e}", exc_info=True)
# --- NEW: LOGIC FOR ROUND 1 (BUILD) ---


def handle_build_logic(request_data):
    try:
        task = request_data.get('task')
        brief = request_data.get('brief')
        checks = request_data.get('checks', [])
        
        logging.info(f"--- Starting Build Process for Task: {task} ---")

        attachments = {}
        if request_data.get("attachments"):
            logging.info(f"Processing {len(request_data['attachments'])} attachment(s)...")
            for attachment in request_data["attachments"]:
                try:
                    header, encoded = attachment["url"].split(",", 1)
                    decoded_content = base64.b64decode(encoded).decode("utf-8")
                    attachments[attachment["name"]] = decoded_content
                    logging.info(f"Successfully decoded attachment: {attachment['name']}")
                except Exception as e:
                    logging.error(f"Failed to decode attachment {attachment['name']}: {e}")

        html_code = generate_code_with_llm(brief, checks, attachments=attachments)
        if not html_code: 
            logging.error("Aborting build process due to code generation failure.")
            return

        html_code = html_code.replace("```html", "").replace("```", "").strip()

        repo = deploy_to_github(task, brief, html_code)
        if not repo: return

        pages_url = enable_and_wait_for_pages(repo)
        if not pages_url: return

        notify_evaluation_server(request_data, repo, pages_url)
        
        logging.info(f"--- Finished Build Process for Task: {task} ---")
    except Exception as e:
        logging.error(f"A critical unhandled error occurred in the build logic thread: {e}", exc_info=True)

def handle_build_request(request_data):
    try:
        # Decide which logic to run based on the "round" number
        if request_data.get("round") == 2:
            handle_revise_logic(request_data)
        else:
            handle_build_logic(request_data)
    except Exception as e:
        logging.error(f"A critical error occurred in the main handler: {e}", exc_info=True)


# --- FLASK API ENDPOINTS ---
@app.route('/')
def index(): return "Hello, World!"

@app.route('/api/build', methods=['POST'])
def build_app():
    request_data = request.get_json()
    if not request_data or request_data.get('secret') != MY_SECRET:
        return jsonify({"error": "Forbidden"}), 403
    
    logging.info("Request received and verified. Starting build thread.")
    
    build_thread = threading.Thread(target=handle_build_request, args=(request_data,))
    build_thread.start()
    
    return jsonify({"message": "Request received and verified. Build process started."}), 200

# if __name__ == '__main__':
#     app.run(port=8000, debug=True, use_reloader=False)

if __name__ == '__main__':
    # FOR HUGGING FACE SPACES: Use port 7860 and host 0.0.0.0
    app.run(host='0.0.0.0', port=7860, debug=True, use_reloader=False)
