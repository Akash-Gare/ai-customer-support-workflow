import json
import os
from groq import Groq
from utils.prompts import SYSTEM_FAQ_PROMPT

def refine_escalation_reason(text: str, current_reason: str) -> str:
    """
    Refines and validates the escalation reason.
    Specifically safeguards against false positive 'Medical query detected' classifications 
    for product brands (like Botox brand questions), operational details, or supplier info.
    Only allows 'Medical query detected' if explicit medical keywords are present.
    """
    current_reason = current_reason.strip()
    if current_reason == "Medical query detected":
        text_lower = text.lower()
        # Medical signals indicating true safety, health risks, side effects, recovery, suitability
        medical_signals = [
            "safe", "hurt", "pain", "side effect", "allergy", "infection", 
            "danger", "pregnant", "breastfeeding", "headache", "health", 
            "risk", "suitability", "recover", "healing", "swell", "bruise",
            "complication", "contraindication", "symptom", "illness", "medical suit"
        ]
        # If none of the explicit safety signals exist, reclassify as SOP missing info
        if not any(signal in text_lower for signal in medical_signals):
            return "Requested information is unavailable in SOP"
            
    return current_reason

class FAQHandler:
    """
    Handles FAQ answering strictly grounded in the SOP data.
    Ensures zero hallucination and monitors grounding confidence scores.
    """
    def __init__(self, sop_data: dict, client: Groq = None):
        self.sop_data = sop_data
        self.client = client or Groq(api_key=os.getenv("GROQ_API_KEY"))
        self.model = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")
        
        # Pre-format the SOP JSON for the prompt
        self.sop_json_str = json.dumps(self.sop_data, indent=2)
        self.system_prompt = SYSTEM_FAQ_PROMPT.format(sop_json=self.sop_json_str)

    def answer_question(self, user_message: str, conversation_history: list = None) -> dict:
        """
        Sends the user message and history to the Groq Llama model, returning the structured FAQ response.
        """
        conversation_history = conversation_history or []
        
        # Build the message payload
        messages = [
            {"role": "system", "content": self.system_prompt}
        ]
        
        # Append relevant conversation history
        for msg in conversation_history:
            messages.append({"role": msg["role"], "content": msg["content"]})
            
        # Append current user message
        messages.append({"role": "user", "content": user_message})

        try:
            # Call the Chat Completion API with JSON output format
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                response_format={"type": "json_object"},
                temperature=0.0,
                timeout=12.0
            )
            
            # Parse response
            raw_content = response.choices[0].message.content
            parsed_content = json.loads(raw_content)
            
            # Double check schema safety and inject defaults if keys are missing
            score = float(parsed_content.get("confidence_score", 0.0))
            if score >= 0.8:
                label = "High"
            elif score >= 0.4:
                label = "Medium"
            else:
                label = "Low"

            result = {
                "answer": parsed_content.get("answer", "I could not find that information in our current SOP. I am escalating this conversation to a human support representative."),
                "grounded": parsed_content.get("grounded", False),
                "confidence_score": score,
                "confidence_label": label,
                "reason_for_low_confidence": parsed_content.get("reason_for_low_confidence", ""),
                "requires_escalation": parsed_content.get("requires_escalation", True),
                "escalation_reason": refine_escalation_reason(user_message, parsed_content.get("escalation_reason", "Requested information is unavailable in SOP")),
                "sop_gap_identified": parsed_content.get("sop_gap_identified", "")
            }
            
            # Force escalation if LLM reports low confidence or not grounded
            if not result["grounded"] or result["confidence_score"] < 0.7:
                result["requires_escalation"] = True
                result["escalation_reason"] = "Requested information is unavailable in SOP"
                if not result["sop_gap_identified"] and not result["grounded"]:
                    result["sop_gap_identified"] = f"Query: '{user_message}' is not covered in the current SOP."
                    
            return result

        except Exception as e:
            # Graceful error handling - fail safe by escalating
            return {
                "answer": "I am experiencing temporary technical difficulties. To help you as quickly as possible, I am escalating this conversation to a human support representative.",
                "grounded": False,
                "confidence_score": 0.0,
                "confidence_label": "Low",
                "reason_for_low_confidence": f"Exception raised: {str(e)}",
                "requires_escalation": True,
                "escalation_reason": "Requested information is unavailable in SOP",
                "sop_gap_identified": f"System error during query handling: {str(e)}"
            }
