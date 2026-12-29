"""Graphs module constants."""

# Nombres de grupo — mismos valores que utils.constants.Groups en reciplus-djangoninja.
GROUP_ADMINISTRATOR = "Administrator"
GROUP_DOCTOR = "Doctor"

# Grupos que pueden ver /graphs. Admin ve la plataforma completa; doctor ve solo lo suyo
# (ver apps.graphs.service.get_profits_and_losses).
ALLOWED_GROUPS = {GROUP_ADMINISTRATOR, GROUP_DOCTOR}

ERROR_INVALID_TOKEN = "Token inválido o expirado"
ERROR_NOT_AUTHENTICATED = "No has iniciado sesión"
ERROR_FORBIDDEN = "No tienes permiso para ver esta información"
ERROR_INVALID_DATE = "Fecha inválida, usa el formato AAAA-MM-DD"
ERROR_INVALID_DATE_RANGE = "La fecha inicial no puede ser posterior a la final"

MONTHS_BACK = 12

# Resumen de citas/cobros (get_doctor_summary) — mismos valores que apps.stats en
# reciplus-djangoninja.
STATS_DEFAULT_RANGE_DAYS = 30
PROVIDER_MERCADOPAGO = "mercado_pago"

# Código de intercambio (solo plataformas nativas — Android/iOS/Desktop, ver
# apps.graphs.auth_bridge). Corto a propósito: se canjea segundos después de emitirse.
EXCHANGE_CODE_TTL_SECONDS = 30

# Dependency Track (check_vulnerabilities): van al log y a Discord, no a clientes del API.
DT_NOT_CONFIGURED_MESSAGE = (
    "DT_API_URL_EXTERNAL, DT_API_KEY y DT_PROJECT_UUID no están configuradas; no se envió el SBOM."
)
DT_ATTEMPT_FAILED_MESSAGE = "Intento {attempt}/{attempts} falló: {error}"
DT_SCAN_SUCCESS_MESSAGE = "SBOM enviado a Dependency Track; el análisis de vulnerabilidades se ejecutará allí."
DT_SCAN_FAILED_MESSAGE = "El escaneo falló tras {attempts} intentos: {error}"
DT_SBOM_ERROR_MESSAGE = "Error al generar el SBOM: {error}"
DT_SBOM_EMPTY_MESSAGE = "El archivo SBOM generado está vacío."
DT_WEBHOOK_NOT_CONFIGURED_MESSAGE = "DT_DISCORD_WEBHOOK_URL no está configurada; no se envió el aviso."
DT_ALERT_TITLE = "Falló el escaneo de vulnerabilidades {project}"
DT_ALERT_DESCRIPTION = "Dependency Track falló tras {attempts} intentos.\nÚltimo error: ```{error}```"
DT_ALERT_SEND_ERROR_MESSAGE = "No se pudo enviar el aviso a Discord: {error}"
DT_COMMAND_HELP = "Genera el SBOM de las dependencias y lo envía a Dependency Track para su análisis."
