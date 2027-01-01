from boxes import *
KEEP={0,16,34,63,76,88,101,104,106,130,40,41,66,75,82,85,103,105,110,134,166,168,182}
def chosen():
    bg=json.load(open(os.path.dirname(os.path.abspath(__file__))+'/big.json')); keep={(p,tuple(b)) for n,(p,b) in enumerate(bg) if n in KEEP}
    return {p:[b for c,s,b in k if (b[2]-b[0]<=60 and b[3]-b[1]<=50) or (p,tuple(b)) in keep] for p,k in merged().items()}
