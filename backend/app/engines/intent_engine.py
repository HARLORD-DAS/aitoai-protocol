def extract_intent(requirements:str)->dict:
 text=requirements.strip();low=text.lower()
 return {"summary":text,"data_flow":"sender_to_receiver","expects_acknowledgement":any(x in low for x in ("acknowledge","confirmation","receipt")),"rule_based":True}
