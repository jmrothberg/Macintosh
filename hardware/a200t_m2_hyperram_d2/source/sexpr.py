"""Small KiCad s-expression reader; preserves quoted strings on serialization."""
import re, json
class Q(str): pass
def parse(text):
    tokens=iter(re.findall(r'"(?:\\.|[^"\\])*"|[()]|[^\s()]+',text))
    def read(t):
        if t=='(':
            out=[]
            for n in tokens:
                if n==')': return out
                out.append(read(n))
            raise ValueError('Unclosed expression')
        return Q(json.loads(t)) if t.startswith('"') else t
    return read(next(tokens))
def dump(x):
    if isinstance(x,list): return '('+' '.join(map(dump,x))+')'
    return json.dumps(str(x),ensure_ascii=False) if isinstance(x,Q) else str(x)
def children(x,key): return [v for v in x if isinstance(v,list) and v and v[0]==key]
def child(x,key,default=None): return next(iter(children(x,key)),default)
def prop(x,key): return next((p for p in children(x,'property') if p[1]==key),None)
def library_symbol(lib,name):
    from pathlib import Path
    import copy
    root=parse(Path('/usr/share/kicad/symbols/'+lib+'.kicad_sym').read_text())
    syms={s[1]:s for s in children(root,'symbol')}
    def resolve(n):
        s=copy.deepcopy(syms[n]); ext=child(s,'extends')
        if ext:
            base=resolve(ext[1]); old=base[1]; base[1]=Q(n)
            for sub in children(base,'symbol'): sub[1]=Q(sub[1].replace(old+'_',n+'_',1))
            for p in children(s,'property'):
                prev=prop(base,p[1])
                if prev: base.remove(prev)
                base.append(p)
            return base
        return s
    return resolve(name)
def pins(s):
    return [p for sub in children(s,'symbol') for p in children(sub,'pin')]
if __name__=='__main__':
    import sys
    for item in sys.argv[1:]:
        lib,name=item.split(':'); s=library_symbol(lib,name)
        print(item,prop(s,'Footprint'))
        print([(child(p,'number')[1],child(p,'name')[1],p[1]) for p in pins(s)])
