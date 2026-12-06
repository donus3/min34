import pcbnew, json, sys
b=pcbnew.LoadBoard(sys.argv[1]); out={}
mm=pcbnew.ToMM
def poly(ps):
    res=[]
    for i in range(ps.OutlineCount()):
        o=ps.Outline(i); res.append([[mm(o.CPoint(j).x),mm(o.CPoint(j).y)] for j in range(o.PointCount())])
    return res
ol=pcbnew.SHAPE_POLY_SET(); b.GetBoardPolygonOutlines(ol,False); out['outline']=poly(ol)
edges=[]
for d in b.GetDrawings():
    if d.GetLayer()!=pcbnew.Edge_Cuts: continue
    pt=lambda v:[mm(v.x),mm(v.y)]
    if d.GetShape()==pcbnew.SHAPE_T_ARC: edges.append({'arc':[pt(d.GetStart()),pt(d.GetArcMid()),pt(d.GetEnd())]})
    elif d.GetShape()==pcbnew.SHAPE_T_SEGMENT: edges.append({'line':[pt(d.GetStart()),pt(d.GetEnd())]})
    else: raise SystemExit('unsupported Edge.Cuts shape %s' % d.GetShapeStr())
out['edges']=edges
fps=[]
for fp in b.GetFootprints():
    d={'ref':fp.GetReference(),'fpid':str(fp.GetFPID().GetLibItemName()),'x':mm(fp.GetPosition().x),'y':mm(fp.GetPosition().y),
       'rot':fp.GetOrientationDegrees(),'side':'B' if fp.IsFlipped() else 'F',
       'crtF':poly(fp.GetCourtyard(pcbnew.F_CrtYd)),'crtB':poly(fp.GetCourtyard(pcbnew.B_CrtYd)),'pads':[],'holes':[]}
    for p in fp.Pads():
        for L,name in ((pcbnew.F_Cu,'F'),(pcbnew.B_Cu,'B')):
            if p.IsOnLayer(L):
                ps=pcbnew.SHAPE_POLY_SET(); p.TransformShapeToPolygon(ps,L,0,pcbnew.FromMM(0.005),pcbnew.ERROR_INSIDE)
                d['pads'].append({'layer':name,'net':p.GetNetname(),'poly':poly(ps)})
        if p.GetDrillSizeX()>0: d['holes'].append([mm(p.GetPosition().x),mm(p.GetPosition().y),mm(p.GetDrillSizeX())/2])
    fps.append(d)
out['fps']=fps
tr=[]
for t in b.GetTracks():
    if t.GetClass()=='PCB_VIA': tr.append({'via':1,'x':mm(t.GetPosition().x),'y':mm(t.GetPosition().y),'r':mm(t.GetWidth(pcbnew.F_Cu))/2})
    else: tr.append({'via':0,'a':[mm(t.GetStart().x),mm(t.GetStart().y)],'b':[mm(t.GetEnd().x),mm(t.GetEnd().y)],'w':mm(t.GetWidth()),'layer':t.GetLayerName()})
out['tracks']=tr
json.dump(out,open(sys.argv[2],'w'))
print(len(fps),'fps',len(tr),'tracks', 'outline pts',[len(o) for o in out['outline']])
