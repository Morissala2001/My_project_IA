import streamlit as st
import openai

from openai import OpenAI, AuthenticationError, RateLimitError, APIConnectionError
import hashlib
from datetime import datetime, date
import time

# ==================== CONFIGURATION STREAMLIT CLOUD ====================
# La clé API vient des secrets Streamlit Cloud (plus sécurisé que config.json)
openai.api_key = st.secrets.get("OPENAI_API_KEY")

if not openai.api_key:
    st.error("""
    ⚠️ Configuration missing!

    To set up your chatbot on Streamlit Cloud:

    1. Go to [share.streamlit.io](https://share.streamlit.io)
    2. Select your app
    3. Click "Settings" (gear icon top right)
    4. Go to the "Secrets" tab
    5. Add:

       OPENAI_API_KEY = sk-your-openai-key-here

    6. Save and redeploy
    """)
    st.stop()

# ==================== CONFIGURATION DES LIMITES ====================
LIMITS_CONFIG = {
    "max_requests_per_day": 15,  # Max 15 requests per user per day
    "max_tokens_per_response": 400,  # Max tokens per response
    "cooldown_seconds": 3,  # 3 seconds between requests
    "session_timeout_hours": 24  # Session expires after 24h
}

# ==================== GESTIONNAIRE DE LIMITES ====================
class DailyLimitManager:
    def __init__(self):
        # Initialiser le stockage des limites
        if "daily_limits" not in st.session_state:
            st.session_state.daily_limits = {
                "today": date.today().isoformat(),
                "user_counts": {},
                "user_last_request": {}
            }

        # Générer un ID unique pour cet utilisateur/session
        if "user_id" not in st.session_state:
            user_ip = self.get_user_ip()
            user_agent = self.get_user_agent()
            session_id = f"{user_ip}_{hashlib.md5(user_agent.encode()).hexdigest()[:8]}"
            st.session_state.user_id = session_id

    def get_user_ip(self):
        """Tente de récupérer l'IP de l'utilisateur"""
        try:
            headers = st.query_params
            return "user_" + str(hash(str(time.time())))[:8]
        except:
            return "anonymous_user"

    def get_user_agent(self):
        """Récupère le user-agent"""
        return "streamlit_app"

    def get_user_requests_today(self):
        """Retourne le nombre de requêtes de l'utilisateur aujourd'hui"""
        user_id = st.session_state.user_id
        today = date.today().isoformat()
        if st.session_state.daily_limits["today"] != today:
            st.session_state.daily_limits = {
                "today": today,
                "user_counts": {},
                "user_last_request": {}
            }
        return st.session_state.daily_limits["user_counts"].get(user_id, 0)

    def get_remaining_requests(self):
        """Retourne le nombre de requêtes restantes aujourd'hui"""
        used = self.get_user_requests_today()
        return max(0, LIMITS_CONFIG["max_requests_per_day"] - used)

    def can_make_request(self):
        """Vérifie si l'utilisateur peut faire une nouvelle requête"""
        user_id = st.session_state.user_id
        used = self.get_user_requests_today()
        if used >= LIMITS_CONFIG["max_requests_per_day"]:
            return False, f"Daily limit reached ({LIMITS_CONFIG['max_requests_per_day']} max requests)"
        return True, "OK"

    def record_request(self):
        """Enregistre une nouvelle requête"""
        user_id = st.session_state.user_id
        today = date.today().isoformat()
        if st.session_state.daily_limits["today"] != today:
            st.session_state.daily_limits = {
                "today": today,
                "user_counts": {},
                "user_last_request": {}
            }
        current = st.session_state.daily_limits["user_counts"].get(user_id, 0)
        st.session_state.daily_limits["user_counts"][user_id] = current + 1
        st.session_state.daily_limits["user_last_request"][user_id] = time.time()

# ==================== INITIALISATION ====================
limit_manager = DailyLimitManager()

# ==================== CONFIGURATION DE LA PAGE ====================
st.set_page_config(
    page_title="🤖 NIMBA-1o ChatBot",
    page_icon="💬",
    layout="centered",
    initial_sidebar_state="expanded"
)

# ==================== STYLE CSS ====================
st.markdown("""<style>
.main-header {
    text-align: center;
    padding: 1rem;
    background: linear-gradient(135deg, #1e3c72 0%, #2a5298 100%);
    color: white;
    border-radius: 10px;
    margin-bottom: 1.5rem;
}
.limit-card {
    background: linear-gradient(135deg, #ff416c 0%, #ff4b2b 100%);
    color: white;
    padding: 1rem;
    border-radius: 10px;
    margin: 0.5rem 0;
}
.info-card {
    background: linear-gradient(135deg, #00b4db 0%, #0083b0 100%);
    color: white;
    padding: 1rem;
    border-radius: 10px;
    margin: 0.5rem 0;
}
.chat-message {
    padding: 0.75rem;
    border-radius: 10px;
    margin: 0.5rem 0;
}
.user-message {
    background-color: #e3f2fd;
    border-left: 4px solid #2196f3;
}
.assistant-message {
    background-color: #f5f5f5;
    border-left: 4px solid #4caf50;
}
.stProgress > div > div > div > div {
    background: linear-gradient(90deg, #4caf50, #8bc34a);
}
</style>""", unsafe_allow_html=True)

# ==================== HEADER ====================
st.markdown('<div class="main-header"><h1>🤖 NIMBA-1o ChatBot</h1></div>', unsafe_allow_html=True)

# ==================== SIDEBAR ====================
with st.sidebar:
    st.markdown("🤖", unsafe_allow_html=True)

    used_today = limit_manager.get_user_requests_today()
    remaining = limit_manager.get_remaining_requests()
    total = LIMITS_CONFIG["max_requests_per_day"]
    percentage = (used_today / total) * 100 if total > 0 else 0

    col1, col2 = st.columns(2)
    with col1:
        st.metric("✅ Used", used_today)
    with col2:
        st.metric("📅 Remaining", remaining)

    st.markdown("**Daily Progress:**")
    st.progress(percentage / 100)
    st.caption(f"{used_today} / {total} requests ({percentage:.1f}%)")

    with st.expander("ℹ️ Usage Rules"):
        st.markdown(f"""
        **Daily limits:**
        - {total} max requests per day
        - {LIMITS_CONFIG['cooldown_seconds']} seconds between requests
        - {LIMITS_CONFIG['max_tokens_per_response']} max tokens per response

        **These limits:**
        - Reset at midnight (server time)
        - Are per device/browser
        - Ensure fair service for all users
        """)

    if st.button("🔄 Refresh usage", help="Update counters"):
        st.rerun()

    st.markdown("---")
    st.markdown("**Deployed on:**")
    st.markdown("🚀 **Streamlit Cloud**")
    st.caption("Accessible without account")

# ==================== VÉRIFICATION DES LIMITES ====================
can_request, message = limit_manager.can_make_request()

if not can_request:
    if "Daily limit" in message:
        st.markdown(f"""
        <div class="limit-card">
            <h3>🚫 Daily limit reached</h3>
            <p>You have used your {LIMITS_CONFIG['max_requests_per_day']} daily requests.</p>
            <p><strong>The limits reset at midnight (server time).</strong></p>
            <p><em>Thank you for your understanding!</em></p>
        </div>
        """, unsafe_allow_html=True)

        now = datetime.now()
        reset_time = datetime(now.year, now.month, now.day + 1, 0, 0, 0)
        time_until_reset = reset_time - now
        hours = time_until_reset.seconds // 3600
        minutes = (time_until_reset.seconds % 3600) // 60
        st.info(f"⏰ Reset in about {hours}h {minutes}min")
    else:
        st.warning(f"⏳ {message}")

    st.stop()

# ==================== GESTION DU CHAT ====================
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []

# ==================== AFFICHAGE DE L'HISTORIQUE ====================
st.markdown("### 💬 Conversation")
if not st.session_state.chat_history:
    st.info(f"""
    💡 **Welcome to NIMBA-1o!**

    Ask your first question below.
    You still have **{remaining} requests** available today.
    """)
else:
    for message in st.session_state.chat_history:
        if message["role"] == "user":
            st.markdown(f"""
            <div class="chat-message user-message">
                <strong>👤 You:</strong><br>
                {message["content"]}
            </div>
            """, unsafe_allow_html=True)
        else:
            st.markdown(f"""
            <div class="chat-message assistant-message">
                <strong>🤖 NIMBA-4o:</strong><br>
                {message["content"]}
            </div>
            """, unsafe_allow_html=True)

# ==================== ZONE DE SAISIE ====================
st.markdown("---")
remaining_display = limit_manager.get_remaining_requests()
user_prompt = st.chat_input(
    f"💬 Ask your question ({remaining_display} requests remaining today)...",
    key="chat_input"
)

if user_prompt:
    with st.chat_message("user"):
        st.markdown(user_prompt)
    st.session_state.chat_history.append({"role": "user", "content": user_prompt})
    limit_manager.record_request()
    with st.chat_message("assistant"):
        with st.spinner("NIMBA-4o is thinking..."):
            try:
                response = openai.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=[
                        {
                            "role": "system",
                            "content": """You are NIMBA-4o, a helpful, polite, and concise AI assistant.
Respond clearly and precisely.
Limit answers to 3-4 sentences to save tokens."""
                        },
                        *st.session_state.chat_history
                    ],
                    max_tokens=LIMITS_CONFIG["max_tokens_per_response"],
                    temperature=0.7
                )
                assistant_response = response.choices[0].message.content
                st.markdown(assistant_response)
                st.session_state.chat_history.append({"role": "assistant", "content": assistant_response})
                st.rerun()
            except RateLimitError:
                st.error("⚠️ OpenAI rate limit reached. Please try again in a few minutes.")
            except AuthenticationError:
                st.error("🔑 Authentication error. Check your OpenAI API key in Streamlit secrets.")
            except APIConnectionError:
                st.error("🌐 Connection error. Check your internet connection.")
            except Exception as e:
                st.error(f"❌ Unexpected error: {str(e)}")

# ==================== FOOTER ====================
st.markdown("---")
col1, col2, col3 = st.columns(3)
with col1:
    st.markdown("**🤖 Model**")
    st.caption("GPT-4o-mini")
with col2:
    st.markdown("**📅 Limit**")
    st.caption(f"{LIMITS_CONFIG['max_requests_per_day']}/day")
with col3:
    st.markdown("**🚀 Platform**")
    st.caption("Streamlit Cloud")

# ==================== FONCTIONNALITÉS CACHÉES ====================
if st.secrets.get("ADMIN_MODE", "false") == "true":
    with st.sidebar:
        st.markdown("---")
        st.markdown("### 👑 Admin Mode")
        if st.button("🔄 Reset all limits"):
            st.session_state.daily_limits = {
                "today": date.today().isoformat(),
                "user_counts": {},
                "user_last_request": {}
            }
            st.success("Limits reset!")
            st.rerun()
        st.markdown("**Global stats:**")
        total_users = len(st.session_state.daily_limits.get("user_counts", {}))
        total_requests = sum(st.session_state.daily_limits.get("user_counts", {}).values())
        st.write(f"Users today: {total_users}")
        st.write(f"Total requests: {total_requests}")
