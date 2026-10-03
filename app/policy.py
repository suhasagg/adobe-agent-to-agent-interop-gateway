from dataclasses import dataclass
@dataclass
class Decision:
    allow:bool
    reason:str
    approval:bool=False
class PolicyEngine:
    def evaluate(self,caller:str,target:str,skill:str,risk:str,trust:str)->Decision:
        if trust=="BLOCKED": return Decision(False,"target trust blocked")
        if risk=="BLOCKED": return Decision(False,"skill blocked")
        if risk in {"HIGH","WRITE"}: return Decision(True,"sensitive delegation",True)
        return Decision(True,"allowed")
