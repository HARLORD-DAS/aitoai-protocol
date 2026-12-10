import os
def llm_status():
 configured=bool(os.getenv("LLM_API_KEY"));return {"configured":configured,"provider":os.getenv("LLM_PROVIDER","none") if configured else "none","mode":"provider-configured" if configured else "rule-based-demo"}
# Provider adapter interface is reserved; deterministic rule-based mode is active in this MVP.
