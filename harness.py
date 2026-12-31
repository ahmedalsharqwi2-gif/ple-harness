"""PLE harness v1: planner / executor / critic, stdlib only, no network.
Stage-2 constraints assumed (part2 notes): 2 CPU, 4 GB, no internet,
custom keys blocked, writable /tmp only, 6 h/task, cost on Pareto frontier.
Model access is injected as a callable; this module never holds a key.
"""
import ast, json, math, operator, os, re, time

BUDGET = {"max_steps": 40, "max_model_calls": 12, "max_seconds": 5.5*3600}

UNITS = {  # to SI base: m, kg, Pa, J, W, K
 "mm":("m",1e-3),"cm":("m",1e-2),"m":("m",1.0),"km":("m",1e3),
 "in":("m",0.0254),"ft":("m",0.3048),
 "g":("kg",1e-3),"kg":("kg",1.0),"t":("kg",1e3),"lb":("kg",0.45359237),
 "pa":("Pa",1.0),"kpa":("Pa",1e3),"mpa":("Pa",1e6),"bar":("Pa",1e5),"psi":("Pa",6894.757),
 "j":("J",1.0),"kj":("J",1e3),"kwh":("J",3.6e6),
 "w":("W",1.0),"kw":("W",1e3),"hp":("W",745.699872),
 "n":("N",1.0),"kn":("N",1e3),"mn":("N",1e6),
 "a":("A",1.0),"ma":("A",1e-3),"v":("V",1.0),"kv":("V",1e3),"mv":("V",1e-3),
 "hz":("Hz",1.0),"khz":("Hz",1e3),"mhz":("Hz",1e6),
 "s":("s",1.0),"min":("s",60.0),"h":("s",3600.0),
 "l":("m3",1e-3),"ml":("m3",1e-6),
}
def convert(value, unit):
    base, factor = UNITS[unit.lower()]
    return value*factor, base

_OPS = {ast.Add:operator.add, ast.Sub:operator.sub, ast.Mult:operator.mul,
        ast.Div:operator.truediv, ast.Pow:operator.pow, ast.Mod:operator.mod,
        ast.USub:operator.neg, ast.UAdd:operator.pos}
_FUNCS = {"sqrt":math.sqrt,"log":math.log,"log10":math.log10,"exp":math.exp,
          "sin":math.sin,"cos":math.cos,"tan":math.tan,"abs":abs,"pi":math.pi,"e":math.e}
def safe_eval(expr, variables=None):
    """Arithmetic only: no names except whitelisted funcs/vars, no attributes."""
    tree = ast.parse(expr, mode="eval")
    def ev(node):
        if isinstance(node, ast.Expression): return ev(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value,(int,float)): return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            left, right = ev(node.left), ev(node.right)
            if isinstance(node.op, ast.Pow):
                # Cap exponent and result magnitude so a model-supplied
                # expression like 10**10**8 cannot hang the task.
                if abs(right) > 1000:
                    raise ValueError("exponent too large")
                if left not in (0, 1, -1) and right > 0 and \
                        abs(right) * abs(math.log10(abs(left)) if left else 0) > 300:
                    raise ValueError("power result too large")
            result = _OPS[type(node.op)](left, right)
            if isinstance(result, (int, float)) and abs(result) > 1e308:
                raise ValueError("result magnitude too large")
            return result
        if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](ev(node.operand))
        if isinstance(node, ast.Name):
            if variables and node.id in variables: return variables[node.id]
            if node.id in _FUNCS and not callable(_FUNCS[node.id]): return _FUNCS[node.id]
            raise ValueError(f"unknown name {node.id}")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
           and node.func.id in _FUNCS and callable(_FUNCS[node.func.id]):
            return _FUNCS[node.func.id](*[ev(a) for a in node.args])
        raise ValueError(f"disallowed expression: {ast.dump(node)[:80]}")
    return ev(tree)

_QTY = re.compile(r"(-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s*([A-Za-z]+)\b")
def extract_quantities(text):
    out=[]
    for num, unit in _QTY.findall(text):
        if unit.lower() in UNITS:
            si, base = convert(float(num), unit)
            out.append({"raw":f"{num} {unit}","value_si":si,"unit_si":base})
    return out

def plan(task_text):
    """Deterministic scaffold the model fills in; keeps cost bounded."""
    return [
      {"step":"parse","detail":"extract quantities, convert to SI, list unknowns"},
      {"step":"model","detail":"propose governing equations + assumptions"},
      {"step":"compute","detail":"evaluate every numeric claim with safe_eval"},
      {"step":"critic","detail":"independent re-evaluation, magnitude/unit sanity"},
      {"step":"answer","detail":"final value with SI unit + assumptions stated"},
    ]

def critic_check(claims):
    """claims: [{expr, stated, variables?}] -> per-claim verdicts."""
    verdicts=[]
    for c in claims:
        try:
            got = safe_eval(c["expr"], c.get("variables"))
            ok = math.isclose(got, c["stated"], rel_tol=1e-6, abs_tol=1e-12)
            verdicts.append({"expr":c["expr"],"computed":got,"stated":c["stated"],"ok":ok})
        except Exception as exc:
            verdicts.append({"expr":c["expr"],"computed":None,"stated":c["stated"],"ok":False,"error":str(exc)})
    return verdicts

class Harness:
    def __init__(self, model_call=None, state_path="/tmp/ple-harness-state.json"):
        self.model_call = model_call  # callable(prompt)->str, injected by serve layer
        self.state_path = state_path
        self.started = time.time(); self.model_calls = 0
    def _save(self, state):
        tmp = self.state_path + ".tmp"
        with open(tmp,"w") as f: json.dump(state,f)
        os.replace(tmp, self.state_path)
    def run(self, task_text):
        state = {"task":task_text,"plan":plan(task_text),
                 "quantities":extract_quantities(task_text),"status":"planned"}
        self._save(state)
        if self.model_call is None:
            state["status"]="awaiting_model"  # local v1: no key, no spend
            self._save(state); return state
        if self.model_calls >= BUDGET["max_model_calls"]:
            state["status"]="budget_exhausted"; self._save(state); return state
        self.model_calls += 1
        state["model_reply"] = self.model_call(task_text)
        state["status"]="model_replied"; self._save(state); return state


FAILURE_CATEGORIES = ["parse","unit","equation","arithmetic","file_format",
  "missing_deliverable","tool_error","timeout","budget","model_refusal","other"]
def classify_failure(note):
    """Bucket a dev-task failure note for the writeup failure-breakdown figure."""
    n=(note or "").lower()
    rules=[("unit",["unit","dimension","si ","conversion"]),
           ("arithmetic",["arithmetic","miscalc","numeric","rounding"]),
           ("equation",["equation","formula","assumption","model choice"]),
           ("file_format",["xlsx","dxf","ifc","format","corrupt","unreadable"]),
           ("missing_deliverable",["missing","not produced","no file","absent"]),
           ("tool_error",["mcp","tool error","command failed","exec"]),
           ("timeout",["timeout","timed out","deadline"]),
           ("budget",["budget","cost cap","token limit"]),
           ("parse",["misread","parse","misunderstood","wrong quantity"]),
           ("model_refusal",["refusal","refused","declined"])]
    for cat,keys in rules:
        if any(k in n for k in keys): return cat
    return "other"

class CostLedger:
    """Per-task cost accounting for score-vs-cost (Pareto) decisions."""
    def __init__(self): self.entries=[]
    def add(self, model, tokens_in, tokens_out, seconds, score=None):
        e={"model":model,"tokens_in":int(tokens_in),"tokens_out":int(tokens_out),
           "seconds":float(seconds),"score":score}
        self.entries.append(e); return e
    def summary(self):
        by={}
        for e in self.entries:
            m=by.setdefault(e["model"],{"runs":0,"tokens":0,"seconds":0.0,"scores":[]})
            m["runs"]+=1; m["tokens"]+=e["tokens_in"]+e["tokens_out"]
            m["seconds"]+=e["seconds"]
            if e["score"] is not None: m["scores"].append(e["score"])
        for m in by.values():
            m["mean_score"]=(sum(m["scores"])/len(m["scores"])) if m["scores"] else None
            del m["scores"]
        return by

def build_prompt(task_text, quantities=None):
    """Model prompt scaffold: forces SI, stated assumptions, checkable claims."""
    q = quantities if quantities is not None else extract_quantities(task_text)
    return ("You are solving a physical-engineering task. Work in SI units. "
      "State every assumption. Give each numeric result as an arithmetic "
      "expression that can be re-evaluated independently, with its SI unit. "
      "Write deliverables to the exact paths requested, then summarise.\n"
      f"Extracted quantities (SI): {json.dumps(q)}\nTask:\n{task_text}")
