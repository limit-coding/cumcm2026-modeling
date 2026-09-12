import json,threading
from experiments4 import ROOT,make_case,DirectionalSession,Robot,LocalTransport
from jammer_sim.client import HttpTransport
from jammer_sim.server import make_server
from controller4 import Controller,Config

if __name__=='__main__':
    cfg=json.loads((ROOT/'results/selected_config.json').read_text());rows=[]
    for seed,layout,beam in [(700,'boundary','outward'),(701,'minimum_radius','tangent')]:
        scenario,directions=make_case(seed,layout,'constant_negative',beam)
        results=[]
        for mode in ('direct','http'):
            session=DirectionalSession(scenario,directions)
            if mode=='http':
                server=make_server(session,port=0)
                thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
                transport=HttpTransport(f'http://127.0.0.1:{server.server_address[1]}')
            else:transport=LocalTransport(session.dispatch)
            robot=Robot(transport)
            try:res=Controller(lambda path,args:robot.action(path,**args),Config(**cfg)).run()
            finally:
                if mode=='http':server.shutdown();server.server_close();thread.join()
            results.append(res)
        assert all(r['complete'] for r in results)
        assert results[0]['virtual_time_s']==results[1]['virtual_time_s']
        assert results[0]['cleared_channels']==results[1]['cleared_channels']
        rows.append(dict(seed=seed,layout=layout,equivalent=True,virtual_time_s=results[0]['virtual_time_s'],
                         direct_program_s=results[0]['program_time_s'],http_program_s=results[1]['program_time_s']))
    (ROOT/'results/http_verification.json').write_text(json.dumps(rows,indent=2));print(json.dumps(rows,indent=2))
