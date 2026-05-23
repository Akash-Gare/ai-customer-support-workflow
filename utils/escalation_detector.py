import json
import os
import re
from groq import Groq
from utils.prompts import SYSTEM_ESCALATION_PROMPT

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

class EscalationDetector:
    """
    Hybrid Escalation Detector for Bloom Aesthetics Clinic support.
    Combines rule-based keyword triggers with LLM-based semantic analysis.
    """
    def __init__(self, client: Groq = None):
        # Allow passing an existing client or instantiate using environment variables
        self.client = client or Groq(api_key=os.getenv("GROQ_API_KEY"))
        self.model = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")

        # Heuristic keywords for pre-filtering (case-insensitive)
        self.human_keywords = [r"\bhuman\b", r"\bspeak to a\b", r"\bperson\b", r"\brepresentative\b", r"\bmanager\b", r"\boperator\b", r"\bsomeone\b"]
        self.complaint_keywords = [r"\bterrible\b", r"\bworst\b", r"\bad service\b", r"\bhorrible\b", r"\bcomplain\b", r"\bdisappointed\b", r"\buseless\b"]
        self.sentiment_keywords = [r"\bangry\b", r"\bfrustrated\b", r"\bannoyed\b", r"\bhate\b", r"\bpissed\b"]
        self.negotiate_keywords = [r"\bdiscount\b", r"\bcheaper\b", r"\bnegotiate\b", r"\blover price\b", r"\bdeal\b", r"\bfreebie\b"]
        self.medical_keywords = [r"\bsafe\b", r"\bhurt\b", r"\bpain\b", r"\bside effect\b", r"\ballergy\b", r"\binfection\b", r"\bdangerous\b", r"\bpregnant\b", r"\bbreastfeeding\b"]

    def run_heuristic_checks(self, text: str) -> dict:
        """
        Quick regex-based checks for explicit triggers.
        Returns a dict with trigger details if found, or None.
        """
        text_lower = text.lower()
        
        # Check human requests
        for pattern in self.human_keywords:
            if re.search(pattern, text_lower):
                return {"escalate": True, "trigger_detected": "Human assistance requested", "reason": f"Matched human keyword: '{pattern.replace(r'\\b', '')}'"}

        # Check complaints
        for pattern in self.complaint_keywords:
            if re.search(pattern, text_lower):
                return {"escalate": True, "trigger_detected": "Customer frustration detected", "reason": f"Matched complaint keyword: '{pattern.replace(r'\\b', '')}'"}

        # Check angry sentiment
        for pattern in self.sentiment_keywords:
            if re.search(pattern, text_lower):
                return {"escalate": True, "trigger_detected": "Customer frustration detected", "reason": f"Matched frustrated keyword: '{pattern.replace(r'\\b', '')}'"}

        # Check negotiation
        for pattern in self.negotiate_keywords:
            if re.search(pattern, text_lower):
                return {"escalate": True, "trigger_detected": "Pricing negotiation detected", "reason": f"Matched pricing negotiation keyword: '{pattern.replace(r'\\b', '')}'"}

        # Check medical questions
        for pattern in self.medical_keywords:
            if re.search(pattern, text_lower):
                return {"escalate": True, "trigger_detected": "Medical query detected", "reason": f"Matched medical concern keyword: '{pattern.replace(r'\\b', '')}'"}

        return None

    def run_llm_checks(self, user_message: str, conversation_history: list) -> dict:
        """
        Calls Groq Llama to analyze sentiment and out-of-scope medical/pricing negotiations.
        """
        messages = [
            {"role": "system", "content": SYSTEM_ESCALATION_PROMPT}
        ]
        
        # Add context from conversation history (limit to last 4 messages for token efficiency)
        context = conversation_history[-4:] if conversation_history else []
        for msg in context:
            messages.append({"role": msg["role"], "content": msg["content"]})
            
        # Append the new user message
        messages.append({"role": "user", "content": user_message})

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                response_format={"type": "json_object"},
                temperature=0.0,
                timeout=10.0
            )
            result = json.loads(response.choices[0].message.content)
            return result
        except Exception as e:
            # Safe default fallback on API error: log error, don't block
            return {
                "escalate": False,
                "trigger_detected": "None",
                "reason": f"LLM check failed due to error: {str(e)}",
                "confidence_score": 1.0
            }

    def analyze(self, user_message: str, conversation_history: list = None) -> dict:
        """
        Main entry point for escalation checking. Run heuristics first, then LLM.
        """
        conversation_history = conversation_history or []
        
        # 1. Quick heuristic check
        heuristic_res = self.run_heuristic_checks(user_message)
        if heuristic_res:
            heuristic_res["confidence_score"] = 1.0
            heuristic_res["method"] = "heuristic"
            return heuristic_res
            
        # 2. Deep semantic LLM check
        llm_res = self.run_llm_checks(user_message, conversation_history)
        llm_res["method"] = "llm"
        llm_res["trigger_detected"] = refine_escalation_reason(user_message, llm_res.get("trigger_detected", "None"))
        
        # Override escalation boolean if refined trigger became None
        if llm_res["trigger_detected"] == "None":
            llm_res["escalate"] = False
        else:
            llm_res["escalate"] = True
            
        return llm_res
