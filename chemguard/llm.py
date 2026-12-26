"""Optional OpenAI Responses API selection adapter.

The model only receives candidate IDs and fixed finding codes, never molecular
structures, calculation files, free text or hidden reasoning.
"""
import json
import os

def openai_selector(model, client=None):
    if not isinstance(model,str) or not model.strip():
        raise ValueError("Explicitly select an API model.")
    if client is None:
        if not os.environ.get("OPENAI_API_KEY"):
            raise ValueError("Set OPENAI_API_KEY locally to opt in to API calls.")
        from openai import OpenAI
        client=OpenAI(timeout=15.0,max_retries=0)
    def select(state):
        prompt=("Choose exactly one candidate ID from remaining_ids. "
                "Use the abstract feedback codes if relevant. "
                "Return only JSON with one integer field named candidate_id. "
                "Do not propose chemistry or claim a candidate is valid. "
                "The deterministic harness decides admission.\n"
                +json.dumps(state,separators=(",",":")))
        response=client.responses.create(model=model,input=prompt,store=False)
        raw=response.output_text
        if not isinstance(raw,str) or len(raw)>256:
            raise ValueError("Invalid response size/type.")
        obj=json.loads(raw)
        if not isinstance(obj,dict) or set(obj)!={"candidate_id"} or type(obj["candidate_id"]) is not int:
            raise ValueError("Invalid selection schema.")
        return obj["candidate_id"]
    return select
