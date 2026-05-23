import json
import os
import sys
import time
from datetime import datetime
from dotenv import load_dotenv
from colorama import init, Fore, Back, Style
from groq import Groq

# Initialize colorama for cross-platform colored terminal outputs
init(autoreset=True)

# Safe wrapper classes to prevent UI/color-related attribute errors from crashing the app
class SafeAnsi:
    def __init__(self, original):
        self._original = original
    def __getattr__(self, name):
        try:
            return getattr(self._original, name)
        except Exception:
            return ""

# Wrap colorama objects safely to guarantee no crashes on color codes
Fore = SafeAnsi(Fore)
Style = SafeAnsi(Style)
Back = SafeAnsi(Back)

# Try loading environment variables
load_dotenv()

# Verify imports from utils package
try:
    from utils.prompts import SYSTEM_FAQ_PROMPT
    from utils.faq_handler import FAQHandler
    from utils.escalation_detector import EscalationDetector
    from utils.qualification import QualificationManager
    from utils.summary_generator import SummaryGenerator
except ImportError as e:
    print(Fore.RED + f"Critical Error: Failed to import utilities. {str(e)}")
    sys.exit(1)

# Ensure the transcripts directory exists
os.makedirs("transcripts", exist_ok=True)

class SessionState:
    """
    Centralized container holding the active state and memory of the dialogue session.
    Keeps trace of stage transitions, B2B qualification answers, and safety events.
    """
    def __init__(self):
        self.history = []
        self.current_stage = "Welcome"
        self.qualification_answers = {
            "business_type": "Not Provided",
            "team_size": "Not Provided",
            "current_tools_process": "Not Provided"
        }
        self.qualification_step = 0  # 0: Not started, 1: Business type, 2: Team size, 3: Tools/Process, 4: Completed
        self.escalation_status = "No Escalation Required"
        self.escalation_reasons = []
        self.sop_gaps = []
        self.unanswered_questions_count = 0
        self.questions_asked = []
        self.customer_intent = "General inquiry"

def check_groq_key() -> str:
    """
    Checks if the Groq API Key is configured. Prompts the user if missing.
    """
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        print(Fore.YELLOW + "WARNING: GROQ_API_KEY environment variable not found in .env or system environment.")
        print(Fore.CYAN + "To continue, you can paste your Groq API Key here, or exit and configure your .env file.")
        user_key = input(Fore.WHITE + "Enter Groq API Key (or press Enter to exit): ").strip()
        if not user_key:
            print(Fore.RED + "Exiting: API key is required to run the Groq customer support system.")
            sys.exit(1)
        os.environ["GROQ_API_KEY"] = user_key
        api_key = user_key
    return api_key

def load_sop_data() -> dict:
    """Loads the clinic standard operating procedure JSON file."""
    sop_path = "sop_data.json"
    if not os.path.exists(sop_path):
        print(Fore.RED + f"Critical Error: Standard Operating Procedure data file '{sop_path}' not found!")
        sys.exit(1)
    try:
        with open(sop_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print(Fore.RED + f"Critical Error: Failed to parse '{sop_path}'. Error: {str(e)}")
        sys.exit(1)

def print_header():
    """Prints a beautiful colored header for the CLI simulation."""
    os.system('cls' if os.name == 'nt' else 'clear')
    print(Fore.GREEN + Style.BRIGHT + "==========================================================")
    print(Fore.GREEN + Style.BRIGHT + "       BLOOM AESTHETICS CLINIC - CUSTOMER SUPPORT FLOW    ")
    print(Fore.GREEN + Style.BRIGHT + "==========================================================")
    print(Fore.YELLOW + "  Interactive AI Agent powered by Groq & Llama grounded in strict Clinic SOP guidelines.")
    print(Fore.CYAN + "  Type " + Fore.WHITE + Style.BRIGHT + "exit" + Fore.CYAN + " or " + Fore.WHITE + Style.BRIGHT + "quit" + Fore.CYAN + " at any time to end the session.")
    print(Fore.GREEN + Style.BRIGHT + "==========================================================\n")

def save_transcript(state: SessionState, summary: dict):
    """
    Saves a clean, timestamped markdown transcript of the session to the transcripts/ directory.
    """
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"transcripts/session_{timestamp}.md"
    
    # Map status to appropriate file alias
    if state.escalation_status == "Escalated to Human Support":
        if any("Medical query" in r or "medical" in r.lower() for r in state.escalation_reasons):
            alias_filename = "transcripts/escalation.md"
        else:
            alias_filename = "transcripts/out_of_scope.md"
    elif state.qualification_step >= 4:
        alias_filename = "transcripts/qualification.md"
    else:
        alias_filename = "transcripts/in_scope.md"

    summary_filename = "transcripts/summary.md"

    # Construct clean markdown file
    md_content = f"""# Bloom Aesthetics Clinic - Session Transcript
- **Timestamp**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
- **Current Stage**: {state.current_stage}
- **Escalation Status**: {state.escalation_status}
- **Escalation Reasons**: {', '.join(state.escalation_reasons) if state.escalation_reasons else 'None'}
- **SOP Gaps Identified**: {', '.join(state.sop_gaps) if state.sop_gaps else 'None'}

## 💬 Conversation History
"""
    for msg in state.history:
        role = "Customer" if msg["role"] == "user" else "AI Support Agent"
        md_content += f"\n**{role}**: {msg['content']}\n"

    md_content += f"""
## 📋 Qualification Responses
- **Business Type**: {state.qualification_answers.get('business_type', 'Not Provided')}
- **Team Size**: {state.qualification_answers.get('team_size', 'Not Provided')}
- **Current Tools**: {state.qualification_answers.get('current_tools_process', 'Not Provided')}

## 📑 Structured AI Post-Session Summary
```json
{json.dumps(summary, indent=2)}
```
"""
    try:
        # Write files
        with open(filename, "w", encoding="utf-8") as f:
            f.write(md_content)
        with open(alias_filename, "w", encoding="utf-8") as f:
            f.write(md_content)
        with open(summary_filename, "w", encoding="utf-8") as f:
            f.write(md_content)
            
        print(Fore.LIGHTBLACK_EX + f"\n[System Log] Session transcript saved successfully to {filename} and {alias_filename}.")
    except Exception as e:
        print(Fore.RED + f"\n[System Log] Failed to save session transcript: {str(e)}")

def main():
    # 1. Initialize API key and load SOP
    api_key = check_groq_key()
    sop_data = load_sop_data()
    
    # 2. Instantiate Groq and managers
    client = Groq(api_key=api_key)
    faq_handler = FAQHandler(sop_data, client)
    escalation_detector = EscalationDetector(client)
    qualification_mgr = QualificationManager()
    summary_gen = SummaryGenerator(client)

    # 3. Initialize state container
    state = SessionState()

    print_header()
    welcome_msg = "Hello! Welcome to Bloom Aesthetics Clinic support. How can I assist you with our hours, services, or bookings today?"
    print(Fore.GREEN + Style.BRIGHT + "AI Agent: " + Fore.WHITE + welcome_msg + "\n")
    state.history.append({"role": "assistant", "content": welcome_msg})

    # Main Conversation Loop
    while True:
        try:
            # Clean styling spacing between turns
            user_msg = input(Fore.CYAN + Style.BRIGHT + "Customer: " + Fore.WHITE).strip()
            if not user_msg:
                continue

            # Check if user wants to exit
            if user_msg.lower() in ["exit", "quit", "end"]:
                print(Fore.YELLOW + "\nSession ended by user. Generating final conversation summary...")
                state.current_stage = "Completed"
                break

            state.history.append({"role": "user", "content": user_msg})

            # --- STAGE 3: ESCALATION DETECTION ---
            # Real-time scan of the incoming message for triggers
            escalation_result = escalation_detector.analyze(user_msg, state.history[:-1])
            
            if escalation_result.get("escalate", False):
                reason = escalation_result.get("trigger_detected", "Requested information is unavailable in SOP")
                state.escalation_reasons.append(reason)
                state.escalation_status = "Escalated to Human Support"
                state.current_stage = "Escalated"
                
                # Polite human hand-off statement matching expected guidelines exactly
                escalation_msg = (
                    "I could not find that information in our current SOP.\n"
                    "I am escalating this conversation to a human support representative."
                )
                print(Fore.RED + Style.BRIGHT + "\nAI Agent (Escalated):\n" + Fore.WHITE + escalation_msg + "\n")
                state.history.append({"role": "assistant", "content": escalation_msg})
                break

            # Track all questions asked for summary report
            if "?" in user_msg or any(k in user_msg.lower() for k in ["botox", "filler", "consult", "open", "hour", "book", "price", "cost", "cancel"]):
                state.questions_asked.append(user_msg)

            # --- STAGE 2: LEAD QUALIFICATION STATE MANAGEMENT ---
            # When qualification is in progress, treat input strictly as B2B onboarding responses
            # DO NOT run FAQ handler or SOP ground checks on answers
            if 1 <= state.qualification_step <= 3:
                user_ans = user_msg.strip()
                
                # Save response and advance state
                if state.qualification_step == 1:
                    state.qualification_answers["business_type"] = user_ans
                    state.qualification_step = 2
                    prompt_str = qualification_mgr.questions[2]
                elif state.qualification_step == 2:
                    state.qualification_answers["team_size"] = user_ans
                    state.qualification_step = 3
                    prompt_str = qualification_mgr.questions[3]
                elif state.qualification_step == 3:
                    state.qualification_answers["current_tools_process"] = user_ans
                    state.qualification_step = 4
                    state.current_stage = "Completed"
                    prompt_str = "Thank you for the information."
                    
                print(Fore.GREEN + Style.BRIGHT + "\nAI Agent:\n" + Fore.WHITE + prompt_str + "\n")
                state.history.append({"role": "assistant", "content": prompt_str})
                continue

            # --- CASE C: FAQ HANDLER ---
            # Process normal FAQ query when qualification is not active
            faq_res = faq_handler.answer_question(user_msg, state.history[:-1])

            # Check grounding and escalation from FAQ Handler
            if faq_res.get("requires_escalation", False):
                state.unanswered_questions_count += 1
                
                # Check for gap identifying
                gap = faq_res.get("sop_gap_identified", "")
                if gap:
                    state.sop_gaps.append(gap)

                # Check if we triggered > 2 unanswered questions
                if state.unanswered_questions_count > 2:
                    reason = "Requested information is unavailable in SOP"
                    state.escalation_reasons.append(reason)
                    state.escalation_status = "Escalated to Human Support"
                    state.current_stage = "Escalated"
                    
                    esc_msg = "I could not find that information in our current SOP. Since we've had a few questions that I couldn't answer, I am escalating this conversation to a human support representative now."
                    print(Fore.RED + Style.BRIGHT + "\nAI Agent (Escalated):\n" + Fore.WHITE + esc_msg + "\n")
                    state.history.append({"role": "assistant", "content": esc_msg})
                    break
                else:
                    # Individual out-of-SOP queries are escalated immediately
                    reason = faq_res.get("escalation_reason", "Requested information is unavailable in SOP")
                    state.escalation_reasons.append(reason)
                    state.escalation_status = "Escalated to Human Support"
                    state.current_stage = "Escalated"
                    
                    esc_msg = faq_res.get("answer")
                    print(Fore.RED + Style.BRIGHT + "\nAI Agent (Escalated):\n" + Fore.WHITE + esc_msg + "\n")
                    state.history.append({"role": "assistant", "content": esc_msg})
                    break
            else:
                # Question answered successfully from SOP grounding
                faq_answer = faq_res.get("answer")
                
                # --- TRANSITION TO LEAD QUALIFICATION ---
                if state.qualification_step == 0:
                    # First successfully answered FAQ transitions immediately to qualification
                    state.qualification_step = 1
                    state.current_stage = "Lead Qualification"
                    
                    # Start conversational qualification flow
                    first_q = qualification_mgr.questions[1]
                    full_response = (
                        f"{faq_answer}\n\n"
                        f"May I ask a few questions to better assist you?\n\n"
                        f"{first_q}"
                    )
                    print(Fore.GREEN + Style.BRIGHT + "\nAI Agent:\n" + Fore.WHITE + full_response + "\n")
                    state.history.append({"role": "assistant", "content": full_response})
                else:
                    # Subsequent FAQ answer
                    print(Fore.GREEN + Style.BRIGHT + "\nAI Agent:\n" + Fore.WHITE + faq_answer + "\n")
                    state.history.append({"role": "assistant", "content": faq_answer})

        except KeyboardInterrupt:
            print(Fore.YELLOW + "\n\nSession interrupted by keyboard. Generating final summary...")
            state.current_stage = "Completed"
            break
        except Exception as e:
            print(Fore.RED + f"\nAn unexpected runtime error occurred: {str(e)}")
            break

    # --- STAGE 4: CONVERSATION SUMMARY & TRANSCRIPT SAVING ---
    print(Fore.YELLOW + "\nProcessing final conversation analysis report. Please wait...\n")
    
    # Synthesize session logs using SummaryGenerator
    summary = summary_gen.generate(
        conversation_history=state.history,
        qualification_details=state.qualification_answers,
        escalation_status=state.escalation_status,
        escalation_reasons=state.escalation_reasons,
        sop_gaps=state.sop_gaps
    )

    # Discovered dynamic intent & questions mapping for robust summary
    intent = summary.get("customer_intent", "N/A")
    questions = summary.get("questions_asked", state.questions_asked)
    reasons = summary.get("escalation_reasons", state.escalation_reasons)
    gaps = summary.get("sop_gaps", state.sop_gaps)
    
    # Print the beautiful structured report exactly in the format requested
    print(Fore.GREEN + Style.BRIGHT + "==========================================================")
    print(Fore.GREEN + Style.BRIGHT + "              POST-SESSION SUMMARY REPORT                 ")
    print(Fore.GREEN + Style.BRIGHT + "==========================================================")
    print(Fore.CYAN + "Customer Intent:")
    print(Fore.WHITE + f"{intent}\n")
    
    print(Fore.CYAN + "Questions Asked:")
    if questions:
        for q in questions:
            print(Fore.WHITE + f"- {q}")
    else:
        print(Fore.WHITE + "None")
    print()
    
    print(Fore.CYAN + "Qualification Responses:")
    q_details = summary.get("qualification_details", state.qualification_answers)
    print(Fore.WHITE + f"- Business Type: {q_details.get('business_type', 'Not Provided')}")
    print(Fore.WHITE + f"- Team Size: {q_details.get('team_size', 'Not Provided')}")
    print(Fore.WHITE + f"- Current Tools: {q_details.get('current_tools_process', 'Not Provided')}\n")
    
    print(Fore.CYAN + "Escalation Status:")
    if state.escalation_status == "Escalated to Human Support":
        print(Fore.RED + Style.BRIGHT + state.escalation_status + "\n")
        print(Fore.CYAN + "Escalation Reason:")
        print(Fore.WHITE + f"{', '.join(reasons) if reasons else 'Requested information is unavailable in SOP'}\n")
    else:
        print(Fore.GREEN + Style.BRIGHT + state.escalation_status + "\n")
        
    print(Fore.CYAN + "SOP Gaps Identified:")
    if gaps:
        for gap in gaps:
            print(Fore.YELLOW + f"- {gap}")
    else:
        print(Fore.GREEN + "None")
    print()

    print(Fore.CYAN + "Recommended Next Action:")
    print(Fore.WHITE + Style.BRIGHT + summary.get("recommended_next_action", "Review transcript and follow up."))
    print(Fore.GREEN + Style.BRIGHT + "==========================================================\n")

    # Save outputs to transcripts/ directory
    save_transcript(state, summary)

if __name__ == "__main__":
    main()
