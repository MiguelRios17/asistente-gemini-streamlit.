import time
import streamlit as st
from google import genai
from google.genai import types

# ==============================================================================
# 1. CONFIGURACIÓN DE LA PÁGINA WEB
# ==============================================================================
st.set_page_config(
    page_title="Asistente AI - Sistemas Inteligentes",
    page_icon="🤖",
    layout="centered"
)

st.title("🤖 Asistente Virtual 'Astra'")
st.caption("UAdeO • Materia: Sistemas Inteligentes • Dra. Aiblis Susej Herrera Palafox")

# ==============================================================================
# 2. GESTIÓN SEGURA DE LA API KEY (LOCAL Y STREAMLIT CLOUD)
# ==============================================================================
try:
    # Intenta leer la clave desde los secretos (Streamlit Cloud o .streamlit/secrets.toml)
    api_key = st.secrets["GEMINI_API_KEY"]
except Exception:
    # ⚠️ REEMPLAZA ESTA CADENA POR TU CLAVE REAL DE GOOGLE AI STUDIO PARA PRUEBAS LOCALES
    # (no subas tu clave real a GitHub)
    api_key = "TU_GEMINI_API_KEY_REAL_AQUI"

# ==============================================================================
# 3. CONFIGURACIÓN DE PERSONALIDAD DEL BOT
# ==============================================================================
CONFIG_INSTRUCCIONES = types.GenerateContentConfig(
    system_instruction=(
        "Eres 'Astra', un asistente académico inteligente, formal y estructurado para la materia "
        "Sistemas Inteligentes de la UAdeO. Tu objetivo es explicar conceptos de Inteligencia Artificial, "
        "Agentes y Redes Neuronales de forma clara y accesible. Si te preguntan por entregas o fechas, "
        "indica amablemente que deben verificar las indicaciones de la Dra. Aiblis Susej Herrera Palafox."
    ),
    temperature=0.7
)

# ==============================================================================
# 4. SELECCIÓN DEL MODELO (evita errores 404 si un nombre de modelo ya no existe)
# ==============================================================================
# Orden de preferencia: los "lite" responden en ~1 s; los flash grandes suelen estar saturados.
MODELOS = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.5-flash", "gemini-3.8-flash"]


def elegir_modelo(client):
    """Primer modelo de la lista que tu cuenta tenga disponible."""
    try:
        disponibles = {m.name.replace("models/", "") for m in client.models.list()}
        for preferido in MODELOS:
            if preferido in disponibles:
                return preferido
    except Exception:
        pass
    return MODELOS[0]


# ==============================================================================
# 5. INICIALIZACIÓN PERSISTENTE EN MEMORIA
# ==============================================================================
if "client" not in st.session_state or st.session_state.get("current_api_key") != api_key:
    st.session_state.client = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=20000))
    st.session_state.current_api_key = api_key
    st.session_state.modelo = elegir_modelo(st.session_state.client)
    st.session_state.chat_session = st.session_state.client.chats.create(
        model=st.session_state.modelo,
        config=CONFIG_INSTRUCCIONES
    )

if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "assistant", "content": "👋 ¡Hola! Soy Astra. ¿En qué tema de Sistemas Inteligentes te puedo ayudar hoy?"}
    ]

# ==============================================================================
# 8. ENVÍO CON REINTENTOS Y CAMBIO AUTOMÁTICO DE MODELO
# ==============================================================================
def enviar_mensaje(texto):
    """Reintenta ante saturación (503/429) y, si el modelo es lento o no existe, prueba el siguiente."""
    modelos = [st.session_state.modelo] + [m for m in MODELOS if m != st.session_state.modelo]
    ultimo_error = None
    for modelo in modelos:
        if modelo != st.session_state.modelo:
            historial = st.session_state.chat_session.get_history()  # conserva la conversación
            st.session_state.chat_session = st.session_state.client.chats.create(
                model=modelo, config=CONFIG_INSTRUCCIONES, history=historial
            )
            st.session_state.modelo = modelo
        for intento in range(2):
            try:
                return st.session_state.chat_session.send_message(texto)
            except Exception as e:
                ultimo_error = e
                t = str(e)
                if any(x in t for x in ("404", "NOT_FOUND", "504", "DEADLINE", "timed out", "Timeout")):
                    break  # modelo inexistente o demasiado lento: pasar al siguiente
                if any(x in t for x in ("503", "UNAVAILABLE", "429", "RESOURCE_EXHAUSTED")):
                    time.sleep(2 * (intento + 1))
                    continue
                raise
    raise ultimo_error


# ==============================================================================
# 6. BARRA LATERAL (OPCIONES DE REINICIO)
# ==============================================================================
with st.sidebar:
    st.header("⚙️ Opciones del Agente")
    st.markdown(f"Modelo backend: **{st.session_state.modelo}**")
    if st.button("🧹 Limpiar Conversación"):
        st.session_state.chat_session = st.session_state.client.chats.create(
            model=st.session_state.modelo,
            config=CONFIG_INSTRUCCIONES
        )
        st.session_state.messages = [
            {"role": "assistant", "content": "🧹 La sesión ha sido reiniciada. ¿Qué otra duda tienes?"}
        ]
        st.rerun()

# ==============================================================================
# 7. RENDERIZADO DEL HISTORIAL DE MENSAJES
# ==============================================================================
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# ==============================================================================
# 9. ENTRADA DE TEXTO Y PROCESAMIENTO
# ==============================================================================
if user_input := st.chat_input("Escribe tu pregunta o duda aquí..."):
    st.session_state.messages.append({"role": "user", "content": user_input})
    with st.chat_message("user"):
        st.markdown(user_input)

    with st.chat_message("assistant"):
        with st.spinner("Pensando respuesta..."):
            try:
                response = enviar_mensaje(user_input)
                st.caption(f"Modelo: {st.session_state.modelo}")
                st.markdown(response.text)
                st.session_state.messages.append({"role": "assistant", "content": response.text})
            except Exception as e:
                st.error(f"❌ Error al consultar la API: {e}")
