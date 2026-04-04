"""Protocol message types and templates."""

# Discovery
PING = "<--ping--></--ping-->"
BOT_INFO_TEMPLATE = "<--bot_info-->{}</--bot_info-->"

# Connection
CLAIM_CONNECTION_TEMPLATE = "<--claim_connection-->{}</--claim_connection-->"
ACCEPT_CONNECTION_TEMPLATE = "<--accept_connection-->{}</--accept_connection-->"
BREAK_CONNECTION_TEMPLATE = "<--break_connection-->{}</--break_connection-->"
BREAK_CONNECTION_ACCEPT_TEMPLATE = "<--break_connection_accept-->{}</--break_connection_accept-->"

# Control
CONTROL_TEMPLATE = "<--control-->{}</--control-->"
CONTROL_RESPONSE_TEMPLATE = "<--control_response-->{}</--control_response-->"

# State
STATE_PREFIX = "<--state-->"
STATE_SUFFIX = "</--state-->"
