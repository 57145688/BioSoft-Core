"""Typed functional connections, independent from acyclic design dependencies."""
def validate_network(network):
    nodes = {}
    for node in network["nodes"]:
        key = node["id"]
        if not isinstance(key,str) or not key or key in nodes:
            raise ValueError("invalid or duplicate node ID")
        ports = {}
        for port in node["ports"]:
            name = port["id"]
            if not isinstance(name,str) or not name or name in ports:
                raise ValueError("invalid or duplicate port ID")
            if port["medium"] not in ("gas","liquid","signal","optical"):
                raise ValueError("unknown medium")
            if port["direction"] not in ("in","out","bidirectional"):
                raise ValueError("unknown port direction")
            ports[name] = port
        nodes[key] = ports
    seen = set()
    adjacency = {n:set() for n in nodes}
    for edge in network["connections"]:
        a,p = edge["source"]
        b,q = edge["target"]
        if a not in nodes or b not in nodes or p not in nodes[a] or q not in nodes[b]:
            raise ValueError("unknown port")
        if (a,p)==(b,q):
            raise ValueError("self connection")
        s,t=nodes[a][p],nodes[b][q]
        if s["medium"]!=t["medium"] or s["direction"]=="in" or t["direction"]=="out":
            raise ValueError("incompatible ports")
        key=(a,p,b,q)
        if key in seen: raise ValueError("duplicate connection")
        seen.add(key)
        adjacency[a].add(b)
        adjacency[b].add(a)
    components=[]
    remaining=set(nodes)
    while remaining:
        stack=[min(remaining)]
        component=set()
        while stack:
            n=stack.pop()
            if n in component: continue
            component.add(n)
            stack.extend(adjacency[n]-component)
        remaining-=component
        components.append(sorted(component))
    return {"nodes":len(nodes),"connections":len(seen),"components":components,
            "scope":"port compatibility and weak connectivity only"}
