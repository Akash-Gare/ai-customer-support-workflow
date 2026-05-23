# Bloom Aesthetics Clinic - AI Customer Support Workflow

An end-to-end, production-grade conversational AI customer support workflow built in Python using the Groq API and Llama 3.1 models. Specially designed as a high-caliber internship and portfolio submission.

The project implements a CLI-based interactive AI agent that answers customer queries strictly using standard operating procedures (SOP), handles B2B lead qualification, proactively scans conversation for escalation triggers, and generates a structured summary upon completion.

---

## 🌟 Key Features

1. **Strict Contextual Grounding (Zero Hallucination)**
   - The AI answers queries strictly using a local `sop_data.json` database.
   - Any query not answered in the SOP is safely escalated to a human support agent rather than making up answers.
2. **Conversational Lead Qualification Flow**
   - After answering the initial FAQ, the agent seamlessly transitions to qualifying the user with 3 key B2B questions, prompting for **one question at a time** rather than displaying a robotic checklist:
     1. *What type of business are you running?*
     2. *How many team members do you have?*
     3. *What tools or systems are you currently using?*
   - Stores user responses inside a dialogue state machine in memory.
3. **Internalized Confidence Scoring**
   - Evaluates grounding confidence internally (categorizing as `High`, `Medium`, or `Low`), keeping the user interface completely clean and professional.
   - Confidence scoring is hidden from the terminal but fully operational in the background to drive safety validation and out-of-SOP escalation decisions.
4. **Hybrid Escalation Detection & Accurate Classification**
   - Scans every user message using a dual-layer strategy: fast rule-based regex triggers combined with detailed sentiment, complaint, out-of-scope, and medical inquiry scans via Groq Llama.
   - Incorporates a Python-based **Medical Safeguard** that immediately reclassifies false positive medical queries (such as asking for Botox brands or locations) to `"Requested information is unavailable in SOP"` unless actual medical safety keywords are detected.
5. **Interactive Console Experience & Transcripts**
   - High-fidelity colored CLI terminal using `colorama` safely wrapped in `SafeAnsi` to guarantee zero UI-related crashes.
   - Automatically exports beautiful, timestamped markdown transcripts and structured reports under the `transcripts/` directory.

---

## 📂 Project Directory Structure

```
CSW/
│
├── main.py                     # Entry point orchestrating the dialogue state machine
├── requirements.txt            # Python dependencies (groq, python-dotenv, colorama)
├── README.md                   # Complete documentation
├── prompt_design.md            # Explanation of prompts and grounding strategies
├── .env.example                # Blueprint for required environment variables
├── .env                        # Active environment variables (API Key and default model)
├── sop_data.json               # Bloom Aesthetics Clinic SOP (database)
│
├── transcripts/                # Auto-generated & sample transcripts directory
│   ├── in_scope.md             # Successful FAQ interaction log
│   ├── out_of_scope.md         # Triggered out-of-scope query log
│   ├── escalation.md           # Anger/Frustration/Complaint escalation log
│   ├── qualification.md        # Lead qualification completion log
│   └── summary.md              # Auto-generated markdown summaries
│
└── utils/
    ├── __init__.py             # Makes utils a standard Python package
    ├── faq_handler.py          # Handles SOP JSON loading, query routing, and confidence metrics
    ├── escalation_detector.py  # Rule-based and LLM-based trigger and sentiment scans
    ├── qualification.py        # Dialogue state machine for structured questions
    ├── summary_generator.py    # Summarizes conversations into structured JSON logs
    └── prompts.py              # Centralized system and user prompt definitions
```

---

## 🚀 Setup & Installation

### 1. Prerequisites
Ensure you have **Python 3.8+** installed.

### 2. Clone/Copy Project
Navigate to the directory containing the project:
```bash
cd CSW
```

### 3. Install Dependencies
Install all required modules from `requirements.txt`:
```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables
Copy `.env.example` to a new `.env` file:
```bash
cp .env.example .env
```
Open `.env` and add your Groq API key:
```env
GROQ_API_KEY=your_actual_groq_api_key_here
GROQ_MODEL=llama-3.1-8b-instant
```

---

## 💻 Running the Application

Start the CLI support simulator:
```bash
python main.py
```

### Supported Flow Operations:
- **FAQ Queries**: Ask questions about services (Botox, Fillers, Consultations), pricing, cancellation policies, or clinic hours.
- **Lead Qualification**: Answer the sequential questions prompted by the AI.
- **Escalation**: Type angry text, make a medical enquiry, or ask for human support to view immediate, safe hand-offs.
- **Graceful Termination**: Type `exit`, `quit`, or `end` to stop the session. A detailed post-session report is instantly generated.

---

## 📈 Sample Scenarios and Output

### 1. In-Scope FAQ Answering & Qualification
```
Customer: How much is Botox?
AI Agent: Botox treatments start from £200.

May I ask a few questions to better assist you?
What type of business are you running?

Customer: Clinic
AI Agent: How many team members do you have?

Customer: 10
AI Agent: What tools or systems are you currently using?

Customer: WhatsApp
AI Agent: Thank you for the information.
```

### 2. Out-of-Scope / Missing SOP Escalation
```
Customer: Which brand of Botox do you use?
AI Agent (Escalated):
I could not find that information in our current SOP.
I am escalating this conversation to a human support representative.
```

---

## 🛠 Design Trade-offs & Future Improvements

### Trade-offs:
- **State Serialization**: The dialog state is currently managed in-memory using `SessionState`. For a multi-tenant web deployment, this would be refactored into a persistent session store like Redis or PostgreSQL.
- **Synchronous LLM Checks**: Real-time safety scans are synchronous. We optimized this by pre-filtering with fast regex heuristics. In high-traffic scenarios, these calls would run asynchronously (async/await) or using background event buses.

### Future Improvements:
- **Vector Embeddings (RAG)**: If the SOP data expands to hundreds of pages, reading the entire JSON file into the system prompt is inefficient. We would upgrade the `FAQHandler` to use vector embeddings and similarity search (Retrieval-Augmented Generation).
- **Voice Integrations**: Expose the modular handlers via a Twilio API or WebSockets to power phone-based AI customer support.
