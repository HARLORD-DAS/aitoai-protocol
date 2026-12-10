def compare_agents(sender,receiver):
 out=sender.get("output_schema",{}).get("properties",{});inp=receiver.get("input_schema",{}).get("properties",{});fields=[];suggestions=[]
 for key,spec in out.items():
  st=spec.get("type");rt=inp.get(key,{}).get("type");ok=key in inp and (rt is None or st==rt or (rt=="number" and st=="integer"));issue="Missing receiver field" if key not in inp else "Type mismatch"
  fields.append({"field":key,"sender_type":st,"receiver_type":rt,"compatible":ok,"issue":"Compatible" if ok else issue})
  if not ok:suggestions.append(f"Add '{key}' to receiver input schema" if key not in inp else f"Align type of '{key}' (sender: {st}, receiver: {rt}).")
 for key,spec in inp.items():
  if key not in out:fields.append({"field":key,"sender_type":None,"receiver_type":spec.get("type"),"compatible":False,"issue":"Sender does not provide this field"});suggestions.append(f"Provide '{key}' in sender output or make it optional in the receiver.")
 return {"compatible":all(x["compatible"] for x in fields),"fields":fields,"suggestions":suggestions}
