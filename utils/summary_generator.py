import json
import os
from groq import Groq
from utils.prompts import SYSTEM_SUMMARY_PROMPT

class SummaryGenerator:
    """
    Synthesizes the conversation history and metadata at the end of a session
    into a structured post-session analysis report using Groq Llama model.
    """
    def __init__(self, client: Groq = None):
        self.client = client or Groq(api_key=os.getenv("GROQ_API_KEY"))
        self.model = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")

    def generate(self, conversation_history: list, qualification_details: dict, escalation_status: str, escalation_reasons: list, sop_gaps: list) -> dict:
        """
        Creates a structured summary by passing dialogue logs and session parameters to Groq Llama.
        """
        # Format the chat history into a readable transcript for the model
        transcript = []
        for msg in conversation_history:
            role_label = "Customer" if msg["role"] == "user" else "AI Assistant"
            transcript.append(f"{role_label}: {msg['content']}")
        transcript_str = "\n".join(transcript)

        # Assemble input state data
        session_state = {
            "conversation_transcript": transcript_str,
            "qualification_details": qualification_details,
            "escalation_status": escalation_status,
            "escalation_reasons": escalation_reasons,
            "sop_gaps_identified": sop_gaps
        }

        # Build prompt messages
        messages = [
            {"role": "system", "content": SYSTEM_SUMMARY_PROMPT},
            {"role": "user", "content": f"Here is the final state of the customer interaction:\n{json.dumps(session_state, indent=2)}"}
        ]

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                response_format={"type": "json_object"},
                temperature=0.0,
                timeout=15.0
            )

            result = json.loads(response.choices[0].message.content)
            return result

        except Exception as e:
            # Safe local fallback if Groq API fails at the very end
            questions_asked = [
                msg["content"] for msg in conversation_history 
                if msg["role"] == "user" and not msg["content"].strip().startswith(("/", "\\"))
            ]
            return {
                "customer_intent": "Could not synthesize automatically via LLM.",
                "questions_asked": questions_asked,
                "qualification_details": qualification_details,
                "escalation_status": escalation_status,
                "escalation_reasons": escalation_reasons,
                "sop_gaps": sop_gaps if sop_gaps else ["Potential undocumented question in session history"],
                "recommended_next_action": "Review transcript manually. " + 
                                           ("Follow up on qualification details." if escalation_status == "Completed Successfully" 
                                            else "Prioritize immediate human support contact due to escalation.")
            }
