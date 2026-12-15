import warnings

from telegram.warnings import PTBUserWarning

# Conversations mix message and callback states on purpose (per_message=False).
warnings.filterwarnings("ignore", message=r".*CallbackQueryHandler", category=PTBUserWarning)
