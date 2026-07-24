import os
import subprocess
from crewai import Agent, Task, Crew, Process
from langchain_google_genai import ChatGoogleGenerativeAI
from crewai.tools import tool
from github import Github
from dotenv import load_dotenv
load_dotenv()
# --- CONFIGURATION ---
API_KEY = os.getenv("GEMINI_API_KEY")
GITHUB_TOKEN = os.getenv("GITHUB_PERSONAL_ACCESS_TOKEN")

gemini_llm = ChatGoogleGenerativeAI(model="gemini-2.5-flash",api_key=API_KEY)

# 1. Create a Custom AI Tool to connect to GitHub
@tool("fetch_github_issue")
def fetch_github_issue(repo_name: str, issue_number: int) -> str:
    """Fetches the title and body of a GitHub issue to understand the bug."""
    try:
        g = Github(GITHUB_TOKEN)
        repo = g.get_repo(repo_name)
        issue = repo.get_issue(number=issue_number)
        return f"Issue Title: {issue.title}\nDescription: {issue.body}"
    except Exception as e:
        return f"Error fetching issue: {str(e)}"

print("Connecting to GitHub API...")
# 2. read git hub file
@tool("read_github_file")
def read_github_file(repo_name: str, file_path: str) -> str:
    """
    Reads the code content of a specific file in a GitHub repository.
    Provide the repo_name (e.g., 'Nagarajuvuliki/PyTestingAI') and the exact file_path (e.g., 'main.py').
    """
    try:
        # Initialize GitHub connection
        g = Github(os.getenv("GITHUB_PERSONAL_ACCESS_TOKEN"))
        repo = g.get_repo(repo_name)
        
        # Fetch the file object
        file_obj = repo.get_contents(file_path)
        
        # GitHub returns contents in base64, so we decode it to string
        decoded_content = file_obj.decoded_content.decode('utf-8')
        
        # Safety limit to prevent massive files from crashing the LLM context window
        if len(decoded_content) > 15000:
            return f"Error: File is too large ({len(decoded_content)} chars). I can only read up to 15,000 characters."
            
        return (
            f"--- START OF {file_path} ---\n"
            f"{decoded_content}\n"
            f"--- END OF {file_path} ---"
        )
        
    except Exception as e:
        return f"Failed to read '{file_path}'. Are you sure the path is correct? Error details: {str(e)}"
# 3. Create the Local File Writer Tool
@tool("write_local_file")
def write_local_file(file_path: str, new_content: str) -> str:
    """
    Overwrites a local file with new code.
    Provide the relative file_path (e.g., 'app.py') and the complete new_content.
    """
    try:
        # Ensure the file exists before overwriting to prevent the agent from hallucinating paths
        if not os.path.exists(file_path):
            return f"Error: The file {file_path} does not exist locally."
            
        with open(file_path, 'w', encoding='utf-8') as file:
            file.write(new_content)
        return f"Success! File '{file_path}' has been updated locally."
    except Exception as e:
        return f"Error writing to file: {str(e)}"
# 4. Create the Git Automation Tool
@tool("commit_and_push_to_github")
def commit_and_push_to_github(branch_name: str, commit_message: str) -> str:
    """
    Creates a new branch, commits all local changes, and pushes to GitHub.
    Provide a branch_name (e.g., 'fix-issue-1') and a commit_message.
    """
    try:
        # 1. Create and switch to a new branch
        subprocess.run(["git", "checkout", "-b", branch_name], check=True, capture_output=True, text=True)
        
        # 2. Stage all changed files
        subprocess.run(["git", "add", "."], check=True, capture_output=True, text=True)
        
        # 3. Commit the changes
        subprocess.run(["git", "commit", "-m", commit_message], check=True, capture_output=True, text=True)
        
        # 4. Push the new branch to the remote repository
        subprocess.run(["git", "push", "-u", "origin", branch_name], check=True, capture_output=True, text=True)
        
        return f"Successfully committed and pushed to remote branch: {branch_name}"
    
    except subprocess.CalledProcessError as e:
        return f"Git error occurred: {e.stderr}"
    except Exception as e:
        return f"An unexpected error occurred: {str(e)}"
# 5. Define the AI Engineering Team
junior_developer = Agent(
    role='Junior Python Developer',
    goal='Read GitHub issues, read local files, and write the corrected code locally.',
    backstory='You find bugs using the fetch_github_issue tool and then use the write_local_file tool to apply the fix directly to the local codebase.',
    verbose=True,
    tools=[fetch_github_issue, read_github_file, write_local_file], 
    llm=gemini_llm
)

senior_reviewer = Agent(
    role='Senior DevOps Engineer',
    goal='Commit the corrected code and push it to GitHub.',
    backstory='You are responsible for version control. You take the fixed code, create an appropriate branch name, and use the commit_and_push_to_github tool to submit the PR branch.',
    verbose=True,
    tools=[commit_and_push_to_github],
    llm=gemini_llm
)

# 6. Define the Tasks
coding_task = Task(
    description=(
        '1. Fetch Issue #1 from "Nagarajuvuliki/PyTestingAI".\n'
        '2. The bug is in "simplecalc.py". Use your tool to read this file.\n'
        '3. Write the corrected Python code and use your "write_local_file" tool to update "app.py" locally.'
    ),
    expected_output='Confirmation that the local file was updated successfully.',
    agent=junior_developer
)
pr_task = Task(
    description=(
        'The Junior Developer has updated the local files. \n'
        'Use the "commit_and_push_to_github" tool to create a new branch named '
        '"fix/issue-1", commit the changes, and push it to GitHub.'
    ),
    expected_output='Confirmation that the branch was pushed to GitHub.',
    agent=senior_reviewer
)

# 4. Assemble the GitHub Crew
github_dev_crew = Crew(
    agents=[junior_developer, senior_reviewer],
    tasks=[coding_task, pr_task],
    process=Process.sequential 
)

print("AI Junior Developer is reading the GitHub Issue...\n")
final_pr_package = github_dev_crew.kickoff()

print("\n==================================")
print("FINAL PULL REQUEST PACKAGE:")
print("==================================")
print(final_pr_package)