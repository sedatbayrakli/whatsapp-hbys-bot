from core.commands import CommandProcessor
from core.sessions import sessions
import config

def test_tckn():
    config.settings.ALLOWED_NUMBERS = ["905550000000"]
    config.settings.ADMIN_NUMBERS = ["905550000000"]
    
    cmd = CommandProcessor()
    sender = "905550000000"
    
    # 1. Start !pass flow
    print("Sending !pass")
    resp = cmd.process("!pass", sender)
    print("Bot Response:", resp)
    
    # 2. Check session state
    session = sessions.get_session(sender)
    print("Current Session:", session)
    
    # 3. Simulate TCKN entry
    print("Entering TCKN 27982596154")
    resp2 = cmd.process("27982596154", sender)
    print("Bot Response 2:", resp2)

if __name__ == "__main__":
    test_tckn()
