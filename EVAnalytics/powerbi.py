"""Generate a Power BI project with local import partitions and table visuals."""
import json, csv, uuid
from pathlib import Path

def generate(out):
    root=out.parent/'PowerBI'
    report=root/'EV.Report'
    model=root/'EV.SemanticModel'
    for folder in [report,model]:
        folder.mkdir(parents=True,exist_ok=True)
    def put(path,obj):
        path.write_text(json.dumps(obj,indent=2),encoding='utf8')
    put(root/'EV.pbip',dict(version='1.0',artifacts=[dict(report=dict(path='EV.Report'))],settings=dict(enableAutoRecovery=True)))
    put(report/'definition.pbir',dict(version='4.0',datasetReference=dict(byPath=dict(path='../EV.SemanticModel'))))
    put(model/'definition.pbism',dict(version='1.0',settings={}))
    tables=[]
    pages=[]
    for i,(name,title) in enumerate([('daily','Jiaxing monthly energy (kWh)'),('metrics','Model evaluation'),('posts','Test alerts by post'),('zones','Shenzhen test occupancy (%)'),('post_daily','Session details by day'),('zone_daily','Zone utilization'),('end_causes','End reasons'),('peak','Estimated network peak'),('util','Installed capacity utilization'),('fault_predictions',None),('occupancy_predictions',None),('zone_scores',None),('network_load',None)]):
        with (out/(name+'.csv')).open(encoding='utf8') as f:
            headers=next(csv.reader(f))
        columns=[]
        conversions=[]
        for h in headers:
            dtype='string' if h in 'zone post day month time issued start hour split model task district location cause busy session'.split() else 'double'
            columns.append(dict(name=h,dataType=dtype,sourceColumn=h,summarizeBy='none'))
            if dtype=='double':
                conversions.append('{"'+h+'", type number}')
        expression=['let','    Source = Csv.Document(File.Contents("'+str(out/(name+'.csv'))+'"),[Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
          '    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),',
          '    Typed = Table.TransformColumnTypes(Headers, {'+', '.join(conversions)+'}, "en-US")','in','    Typed']
        table=dict(name=name,columns=columns,partitions=[dict(name=name,mode='import',source=dict(type='m',expression=expression))])
        if name=='post_daily':
            table['measures']=[dict(name='Charger fault rate',expression="DIVIDE(SUM('post_daily'[faults]), SUM('post_daily'[sessions]))",formatString='0.00%'),
            dict(name='Energy per session',expression="DIVIDE(SUM('post_daily'[kwh]), SUM('post_daily'[sessions]))",formatString='0.00')]
        tables.append(table)
        if not title: continue
        fields=[{'Column':{'Expression':{'SourceRef':{'Source':'a'}},'Property':h},'Name':name+'.'+h} for h in headers]
        proto={'Version':2,'From':[{'Name':'a','Entity':name,'Type':0}],'Select':fields}
        pos=dict(x=32,y=28,z=0,width=1216,height=660,tabOrder=0)
        config=dict(name=uuid.uuid4().hex[:20],layouts=[dict(id=0,position=pos)],
          singleVisual=dict(visualType='tableEx',projections={'Values':[dict(queryRef=f['Name']) for f in fields]},prototypeQuery=proto,drillFilterOtherVisuals=True))
        binding={'DataReduction':{'DataVolume':3,'Primary':{'Window':{'Count':500}}},'Primary':{'Groupings':[{'Projections':list(range(len(fields)))}]},'Version':1}
        query={'Commands':[{'SemanticQueryDataShapeCommand':{'Query':proto,'Binding':binding,'ExecutionMetricsKind':1}}]}
        visual=dict(**pos,config=json.dumps(config),query=json.dumps(query),filters='[]')
        pages.append(dict(name='ReportSection'+str(i),displayName=title,ordinal=i,displayOption=1,width=1280,height=720,filters='[]',config='{}',visualContainers=[visual]))
    put(model/'model.bim',dict(name='EV',compatibilityLevel=1567,model=dict(culture='en-US',defaultPowerBIDataSourceVersion='powerBI_V3',tables=tables)))
    put(report/'report.json',dict(config=json.dumps(dict(version='5.59',activeSectionIndex=0)),layoutOptimization=0,sections=pages))
if __name__=='__main__':
    generate(Path(__file__).resolve().parent/'build')

