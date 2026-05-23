class QualificationManager:
    """
    Manages the state and dialog flow for lead qualification questions.
    Ensures all 3 required questions are asked sequentially and recorded.
    """
    def __init__(self):
        self.answers = {
            "business_type": "Not Provided",
            "team_size": "Not Provided",
            "current_tools_process": "Not Provided"
        }
        # Step tracking:
        # 0 = Lead qualification not started
        # 1 = Waiting for Business Type
        # 2 = Waiting for Team Size
        # 3 = Waiting for Current Tools/Process
        # 4 = Qualification completed
        self.current_step = 0

        # Predefined questions for high reliability and clean UX
        self.questions = {
            1: "What type of business are you running?",
            2: "How many team members do you have?",
            3: "What tools or systems are you currently using?"
        }

    def start(self) -> str:
        """Starts the qualification process and returns the first question."""
        self.current_step = 1
        return self.questions[1]

    def submit_answer(self, user_input: str) -> str:
        """
        Accepts user input for the current step, records it, and returns the next question or completion signal.
        """
        user_input = user_input.strip()
        if not user_input:
            user_input = "Not Provided"

        if self.current_step == 1:
            self.answers["business_type"] = user_input
            self.current_step = 2
            return self.questions[2]
            
        elif self.current_step == 2:
            self.answers["team_size"] = user_input
            self.current_step = 3
            return self.questions[3]
            
        elif self.current_step == 3:
            self.answers["current_tools_process"] = user_input
            self.current_step = 4
            return "Thank you so much! I have registered your details."

        return ""

    def is_in_progress(self) -> bool:
        """Returns True if the qualification dialogue is active."""
        return 1 <= self.current_step <= 3

    def is_completed(self) -> bool:
        """Returns True if all qualification questions have been successfully answered."""
        return self.current_step >= 4

    def get_summary(self) -> dict:
        """Returns the captured qualification details."""
        return self.answers
