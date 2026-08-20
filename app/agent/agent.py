import os
import json
from typing import List, Dict, Any, Tuple
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage, ToolMessage
from app.config import settings
from app.db.database import SessionLocal
from app.db.repositories import LeadRepository, ChatHistoryRepository
from app.agent.state import StructuredLeadState
from app.tools.knowledge import search_knowledge_base
from app.tools.lead import get_lead, update_lead
from app.tools.booking import book_site_visit, get_booking_status, cancel_site_visit, reschedule_site_visit
from app.tools.email import send_email
from app.tools.sales import send_sales_notification
from app.tools.escalation import create_human_callback
from app.tools.followup import schedule_follow_up
from app.tools.analytics import generate_conversation_summary, generate_lead_analytics


ALL_TOOLS = [
    search_knowledge_base,
    get_lead,
    update_lead,
    book_site_visit,
    get_booking_status,
    cancel_site_visit,
    reschedule_site_visit,
    send_email,
    send_sales_notification,
    create_human_callback,
    schedule_follow_up,
    generate_conversation_summary,
    generate_lead_analytics,
]

TOOL_MAP = {tool.name: tool for tool in ALL_TOOLS}


def load_system_prompt() -> str:
    prompt_path = os.path.join("prompts", "sales_agent_system.md")
    if os.path.exists(prompt_path):
        with open(prompt_path, "r", encoding="utf-8") as f:
            return f.read()
    return "You are Northstar Homes AI Sales Agent."


class SalesAgentOrchestrator:
    def __init__(self):
        self.system_prompt_text = load_system_prompt()

    def get_llm(self) -> ChatOpenAI:
        missing_keys = settings.validate_required_keys()
        if "OPENROUTER_API_KEY" in missing_keys:
            raise ValueError("OPENROUTER_API_KEY is missing or invalid in .env")

        return ChatOpenAI(
            model=settings.OPENROUTER_MODEL,
            openai_api_key=settings.OPENROUTER_API_KEY,
            openai_api_base="https://openrouter.ai/api/v1",
            temperature=0.2,
            max_tokens=300,
        )

    def process_message(self, session_id: str, user_message: str) -> Dict[str, Any]:
        db = SessionLocal()
        executed_actions = []
        try:
            # 1. Fetch or create lead state
            lead = LeadRepository.get_or_create(db, session_id)
            
            # Check if lead is opted out
            if lead.opted_out:
                msg = "You have previously opted out of receiving sales communications from Northstar Homes. If you wish to re-engage, please contact us directly."
                ChatHistoryRepository.add_message(db, session_id, "user", user_message)
                ChatHistoryRepository.add_message(db, session_id, "agent", msg)
                return {
                    "session_id": session_id,
                    "lead_id": lead.lead_id,
                    "message": msg,
                    "actions": [{"tool": "opted_out_check", "status": "blocked"}]
                }

            # 2. Record user message in DB
            ChatHistoryRepository.add_message(db, session_id, "user", user_message)

            # 3. Check for mandatory missing keys before making LLM call
            missing_keys = settings.validate_required_keys()
            if missing_keys:
                err_msg = f"System configuration required: Please set missing API keys in your .env file: {', '.join(missing_keys)}"
                ChatHistoryRepository.add_message(db, session_id, "agent", err_msg)
                return {
                    "session_id": session_id,
                    "lead_id": lead.lead_id,
                    "message": err_msg,
                    "actions": []
                }

            # 4. Construct conversation history context
            raw_history = ChatHistoryRepository.get_history(db, session_id, limit=20)
            
            lead_state = StructuredLeadState(
                lead_id=lead.lead_id,
                session_id=session_id,
                name=lead.name,
                phone=lead.phone,
                email=lead.email,
                configuration=lead.configuration,
                budget=lead.budget,
                interest_level=lead.interest_level,
                purchase_intent=lead.purchase_intent,
                language=lead.language,
                site_visit_requested=lead.site_visit_requested,
                site_visit_status=lead.site_visit_status,
                human_requested=lead.human_requested,
                opted_out=lead.opted_out,
            )

            system_instruction = (
                f"{self.system_prompt_text}\n\n"
                f"### CURRENT CUSTOMER LEAD PROFILE\n"
                f"{lead_state.to_summary_string()}\n"
            )

            messages = [SystemMessage(content=system_instruction)]

            # Convert DB history to LangChain messages
            for h in raw_history[:-1]:  # exclude latest user msg added above
                if h.sender == "user":
                    messages.append(HumanMessage(content=h.content))
                elif h.sender == "agent":
                    messages.append(AIMessage(content=h.content))

            messages.append(HumanMessage(content=user_message))

            # 5. Initialize LLM with tool binding
            llm = self.get_llm()
            llm_with_tools = llm.bind_tools(ALL_TOOLS)

            # Re-entrance tool execution loop (up to 5 turns for multi-tool execution)
            turn_count = 0
            final_response_text = ""

            while turn_count < 5:
                turn_count += 1
                ai_msg = llm_with_tools.invoke(messages)
                messages.append(ai_msg)

                # Check if model requested tool calls
                if not ai_msg.tool_calls:
                    final_response_text = ai_msg.content
                    break

                for tool_call in ai_msg.tool_calls:
                    t_name = tool_call["name"]
                    t_args = tool_call["args"]
                    t_id = tool_call["id"]

                    if t_name in TOOL_MAP:
                        tool_fn = TOOL_MAP[t_name]
                        try:
                            # Invoke tool
                            tool_result = tool_fn.invoke(t_args)
                            executed_actions.append({
                                "tool": t_name,
                                "args": t_args,
                                "result": tool_result
                            })
                            messages.append(ToolMessage(content=str(tool_result), tool_call_id=t_id))
                        except Exception as te:
                            err_str = f"Error executing {t_name}: {str(te)}"
                            executed_actions.append({
                                "tool": t_name,
                                "args": t_args,
                                "error": str(te)
                            })
                            messages.append(ToolMessage(content=err_str, tool_call_id=t_id))

            if not final_response_text:
                final_response_text = "I have processed your request with Northstar Homes."

            # Save final response in DB
            ChatHistoryRepository.add_message(db, session_id, "agent", final_response_text)

            # Refresh updated lead ID
            updated_lead = LeadRepository.get_by_session_id(db, session_id)
            lead_id_res = updated_lead.lead_id if updated_lead else lead.lead_id

            return {
                "session_id": session_id,
                "lead_id": lead_id_res,
                "message": final_response_text,
                "actions": executed_actions
            }

        except Exception as e:
            err_res = f"I'm sorry, an unexpected error occurred while processing your request. Please try again."
            print(f"Orchestrator Exception: {e}")
            return {
                "session_id": session_id,
                "lead_id": lead.lead_id if 'lead' in locals() and lead else "unknown",
                "message": f"Service notification: {str(e)}",
                "actions": executed_actions
            }
        finally:
            db.close()


orchestrator = SalesAgentOrchestrator()
