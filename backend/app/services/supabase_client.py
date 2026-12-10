import os
def get_supabase_status():
 ok=bool(os.getenv("SUPABASE_URL") and os.getenv("SUPABASE_SERVICE_ROLE_KEY"));return {"configured":ok,"mode":"supabase" if ok else "local-demo"}
def get_client():
 if not (os.getenv("SUPABASE_URL") and os.getenv("SUPABASE_SERVICE_ROLE_KEY")):return None
 from supabase import create_client
 return create_client(os.environ["SUPABASE_URL"],os.environ["SUPABASE_SERVICE_ROLE_KEY"])
