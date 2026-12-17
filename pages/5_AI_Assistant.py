import os
import logging
import time

import streamlit as st
from dotenv import load_dotenv
from groq import Groq

from Home import check_session_timeout, reset_activity, initialise_session_state, require_login, initialise_sidebar, log_page_visit, add_background, button_color, add_footer
from app_model.cyber_incidents import get_all_cyber_incidents
from app_model.it_tickets import get_all_it_tickets
from app_model.metadatas import get_all_datasets_metadata
from app_model.db import get_connection
from app_model.config import get_setting

# Constant for rate and session-level limiting
MAX_AI_REQUESTS_PER_SESSION = 50
MAX_AI_REQUESTS_PER_MINUTE = 5

# Constant for rules to be added after each context instruction for each tab
ANTI_HALLUCINATION_RULES=("""
Rules:
    - Use only the information provided.
    - Do not invent or assume facts, causes, dates, users, or technical details.
    - If information is missing, state that it is not available.
    - Clearly separate facts from recommendations.
    - Label suggestions as possibilities, not confirmed information.
    - Do not claim access to data or systems that were not provided.

At the end, include:
    - Confidence level
    - Missing information required for a more accurate analysis
""")

# -----------------------------------------------------------------------------------------
# Helper functions to use across all the tabs on this page

def check_ai_rate_limit():
    """Rate and session-level limiting to prevent users from making too many AI requests."""

    current_time = time.time()
    # Removing timestamps older than 60 seconds
    st.session_state['ai_request_times'] = [t for t in st.session_state['ai_request_times'] if current_time - t < 60]

    # Checking requests in the last 60 seconds
    if len(st.session_state['ai_request_times']) >= MAX_AI_REQUESTS_PER_MINUTE:
        return False, "Too many AI requests. Please wait a minute."
    # Checking total session usage
    if st.session_state['ai_requests'] >= MAX_AI_REQUESTS_PER_SESSION:
        return False, "You have reached the AI usage limit for this session."

    return True, None


def stream_ai_response(client, messages):
    """Send a message to Groq, stream the AI response and return it."""

    # Checking if AI request limits exceeded 
    allowed, message = check_ai_rate_limit()

    # Displaying warning if exceeded
    if not allowed:
        st.warning(message)
        return None

    try:   # to catch any errors when connecting to the Groq client
        # Calling the Groq client to generate a AI response
        response = client.chat.completions.create(
            model="openai/gpt-oss-20b",
            messages=messages,  # sending the conversation created
            stream=True         # requesting the AI response as a stream instead of waiting for the full reply
        )

        # If AI calls not exceeded, and groq accepts current request, incrementing session_state counters
        st.session_state['ai_requests'] += 1
        st.session_state['ai_request_times'].append(time.time())

        with st.chat_message("assistant"):
            placeholder = st.empty()   # an empty container for dynamic updates

            full_reply = ""            # to store the AI response as it builds up
            # Iterating over streamed chunks of text in the AI response
            for chunk in response:
                delta = chunk.choices[0].delta.content       # storing the new text 'delta'
                if delta:
                    full_reply += delta                      # appending 'delta' to 'full_reply'
                    placeholder.markdown(full_reply + "▌")   # Display 'full_reply' followed by a cursor effect in the placeholder

        # Writing the full AI response in the placeholder when streaming is over
        placeholder.markdown(full_reply)
        
        # Returning the full reply
        return full_reply
    except Exception as e:
        logging.error(f"Groq AI request failed: {e}")
        st.error("Unable to connect to Groq AI. Please try again later.")
        return None

# End of helper functions
# -----------------------------------------------------------------------------------------


# Loading environment variables from the .env file
load_dotenv()

# Configuring the page
st.set_page_config(
    page_title="AI Assistant",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Applying styling to the page using CSS
add_background()
button_color()
initialise_sidebar()

# Retrieving, validating and storing the API key
api_key = get_setting("GROQ_API_KEY")
if not api_key:
    st.error("Groq API key not configured.")
    st.stop()

# Creating a Groq client instance using the API key
client = Groq(api_key=api_key)

# Initialising session variables
initialise_session_state()

# Creating a dictionary of default values for different session_state keys specific to this page for rate and session-level limits and messages for different tabs
# ai_request tracks total API calls in the session and ai_request_times tracks recent calls for rate limiting
defaults = {"ai_requests": 0, "ai_request_times": [], "general_messages": [], "incident_messages": [], "metadata_messages": [], "ticket_messages": []}
# Looping through the dictionary and setting each key-value pair
for key, val in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = val

# Checking if user needs to be locked out if inactivity reached
check_session_timeout()

# Checking is user is logged in and displaying welcome message for the specific page
if require_login():
    log_page_visit("AI Assistant")


st.title("Chat with AI Assistant")

# Creating 4 tabs, one for the general chat and the others for each csv file
tab_chat, tab_cyber_incidents, tab_datasets_metadata, tab_it_tickets = st.tabs(
    ["Chat", "Cyber Incidents", "Datasets Metadata", "IT Tickets"]
)

# General AI Chat Tab
with tab_chat:
    # AI general chat context
    ai_context = {
        "role": "system",
        "content": f"""
        You are an AI assistant integrated into a multi-domain intelligence platform in Streamlit.

        Your purpose is to assist users with:
        - Cyber incidents
        - Datasets metadata analysis
        - IT tickets

        You are not a general-purpose chatbot.

        Only answer questions related to:
        - cybersecurity
        - information technology
        - data management
        - this platform

        If a user asks unrelated questions, politely explain that you can only assist with IT, cybersecurity, and platform-related queries.

        Provide clear, professional, and structured responses.

        {ANTI_HALLUCINATION_RULES}
        """
    }

    # Displaying previous conversation history
    for message in st.session_state['general_messages']:
        st.chat_message(message["role"]).write(message["content"])

    # Creating a text input box where the user can type their prompt/message/question
    prompt = st.chat_input("Enter your message", key="general_chat_input")

    if prompt:   # if the user entered a message in the text input box
        reset_activity()

        # # Adding what the user just entered to the list 'messages'
        st.session_state['general_messages'].append({"role": "user", "content": prompt})

        # Creating contextualised messages for Groq
        ai_messages = [ai_context] + st.session_state['general_messages']

        # Calling the function stream_ai_response with the contextualised message to generate the AI response and storing it in 'reply'
        reply = stream_ai_response(client, ai_messages)

        # # If a reply is generated, appending it to the list 'messages' in session_state
        if reply:
            st.session_state['general_messages'].append({"role": "assistant", "content": reply})
            st.rerun()  # refresh the page with the new chats


# Cyber Incident AI Analysis Tab
with tab_cyber_incidents:
    try:
        with get_connection() as conn:
            # Retrieving all cyber incidents and creating a DataFrame
            df_incidents = get_all_cyber_incidents(conn)
    except Exception as e:
        logging.error(f"Failed to load Cyber Incidents for AI analysis: {e}")
        st.error("Unable to load Cyber Incidents.")
        st.stop()

    # Creating a dropdown to select an incident by index, displaying it as Incident followed by the index
    incident_index = st.selectbox("Choose an incident", df_incidents.index, format_func=lambda x: f"Incident {x+1}")

    # Retrieving the selected ticket row
    selected_incident = df_incidents.iloc[incident_index]

    # Converting the row into text format for Groq
    incident_details = selected_incident.to_string()
    
    # Displaying previous conversation history
    for message in st.session_state["incident_messages"]:
        st.chat_message(message["role"]).write(message["content"])

    # Running the analysis if the user click on the button
    if st.button("Analyse this Cyber Incident"):
        reset_activity()
        analysis_prompt = f"""Analyse this cyber incident:

                {incident_details}

                Provide:
                1. Root cause analysis
                2. Immediate actions (bullet points)
                3. Long-term prevention measures
                4. Risk level (Low / Medium / High / Critical)

                {ANTI_HALLUCINATION_RULES}
                """

        # Displaying a clean message in the conversation
        st.session_state["incident_messages"].append({"role": "user", "content": "Analyse the selected cyber incident."})

        # Preparing the full message to send to AI
        # [1:] is slicing to exclude the first item in the conversation history, which is '{"role": "user", "content": "Analyse the selected cyber incident."}'
        ai_messages = [{"role": "system", "content": "You are a senior cybersecurity analyst."}, {"role": "user", "content": analysis_prompt}] + st.session_state["incident_messages"][1:]

        # Calling stream_ai_response() to generate the AI reply and storing it
        reply = stream_ai_response(client, ai_messages)

        # Checking is there is a AI reply
        if reply:
            # Appending the AI reply to incident_messages
            st.session_state["incident_messages"].append({"role": "assistant", "content": reply})
            # Displaying a toast
            st.toast("Analysis complete ✅", icon="🤖")
            st.rerun()   # refresh the page with the new chats

    # Creating a chatbox for the user to ask follow-up questions
    prompt = st.chat_input("Ask a follow-up question about this incident", key="incident_chat_input")
    # Checking if the user has entered a follow-up question
    if prompt:
        reset_activity()
        # Appending the follow-up to incident_messages
        st.session_state["incident_messages"].append({"role": "user", "content": prompt})
        # Preparing the full message to send to AI
        ai_messages = [{"role": "system", "content": "You are a senior cybersecurity analyst."}] + st.session_state["incident_messages"]
        # Calling stream_ai_response() to generate the AI reply and storing it
        reply = stream_ai_response(client, ai_messages)
        # Checking is there is a AI reply
        if reply:
            # Appending the AI reply to incident_messages
            st.session_state["incident_messages"].append({"role": "assistant", "content": reply})
            st.rerun()   # refresh the page with the new chats


# Datasets Metadata AI Analysis Tab
with tab_datasets_metadata:
    try:
        with get_connection() as conn:
            # Retrieving all datasets metadata and creating a DataFrame
            df_metadata = get_all_datasets_metadata(conn)
    except Exception as e:
        logging.error(f"Failed to load Datasets Metadata for AI analysis: {e}")
        st.error("Unable to load Datasets Metadata.")
        st.stop()

    metadata_index = st.selectbox("Choose a dataset metadata", df_metadata.index, format_func=lambda x: f"Dataset Metadata {x+1}")

    for message in st.session_state["metadata_messages"]:
        st.chat_message(message["role"]).write(message["content"])

    if st.button("Analyse this Dataset Metadata"):
        reset_activity()
        selected_metadata = df_metadata.iloc[metadata_index]
        metadata_details = selected_metadata.to_string()
        analysis_prompt = f"""Analyse this dataset metadata:

                {metadata_details}

                Provide:
                1. Purpose of the dataset
                2. Potential security/privacy concerns
                3. Recommend concrete next steps
                4. Risk level (Low / Medium / High / Critical)

                {ANTI_HALLUCINATION_RULES}
                """

        st.session_state["metadata_messages"].append({"role": "user", "content": "Analyse the selected metadata."})
        ai_messages = [{"role": "system", "content": "You are an experienced data scientist."}, {"role": "user", "content": analysis_prompt}] + st.session_state["metadata_messages"][1:]
        reply = stream_ai_response(client, ai_messages)
        if reply:
            st.session_state["metadata_messages"].append({"role": "assistant", "content": reply})
            st.toast("Analysis complete ✅", icon="🤖")
            st.rerun()  

    prompt = st.chat_input("Ask a follow-up question about this metadata", key="metadata_chat_input")
    if prompt:
        reset_activity()
        st.session_state["metadata_messages"].append({"role": "user", "content": prompt})
        ai_messages = [{"role": "system", "content": "You are an experienced data scientist."}] + st.session_state["metadata_messages"]
        reply = stream_ai_response(client, ai_messages)
        if reply:
            st.session_state["metadata_messages"].append({"role": "assistant", "content": reply})
            st.rerun()


# IT Ticket AI Analysis Tab
with tab_it_tickets:
    try:
        with get_connection() as conn:
            # Retrieving all IT Tickets and creating a DataFrame
            df_tickets = get_all_it_tickets(conn)
    except Exception as e:
        logging.error(f"Failed to load IT Tickets for AI analysis: {e}")
        st.error("Unable to load IT Tickets.")
        st.stop()

    ticket_index = st.selectbox("Choose an IT ticket", df_tickets.index, format_func=lambda x: f"Ticket {x+1}")

    for message in st.session_state["ticket_messages"]:
        st.chat_message(message["role"]).write(message["content"])

    if st.button("Analyse this IT Ticket"):
        reset_activity()
        selected_ticket = df_tickets.iloc[ticket_index]
        ticket_details = selected_ticket.to_string()
        analysis_prompt = f"""Analyse this IT Ticket:

                {ticket_details}

                Provide:
                1. Root cause analysis
                2. Systematic troubleshooting steps
                3. Long-term prevention measures
                4. Risk level (Low / Medium / High / Critical)

                {ANTI_HALLUCINATION_RULES}
                """

        st.session_state["ticket_messages"].append({"role": "user", "content": "Analyse the selected ticket."})
        ai_messages = [{"role": "system", "content": "You are an IT operations lead."}, {"role": "user", "content": analysis_prompt}] + st.session_state["ticket_messages"][1:]
        reply = stream_ai_response(client, ai_messages)
        if reply:
            st.session_state["ticket_messages"].append({"role": "assistant", "content": reply})
            st.toast("Analysis complete ✅", icon="🤖")
            st.rerun()  

    prompt = st.chat_input("Ask a follow-up question about this ticket", key="ticket_chat_input")
    if prompt:
        reset_activity()
        st.session_state["ticket_messages"].append({"role": "user", "content": prompt})
        ai_messages = [{"role": "system", "content": "You are an IT operations lead."}] + st.session_state["ticket_messages"]
        reply = stream_ai_response(client, ai_messages)
        if reply:
            st.session_state["ticket_messages"].append({"role": "assistant", "content": reply})
            st.rerun()


add_footer()      # footer
reset_activity()  # reset inactivity timer every time the page reloads (click on tab, etc)