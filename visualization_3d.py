"""The offline Three.js bundle is the same replay for Streamlit and demo HTML."""
import json
from transport_analysis import transport_ledger
from pathlib import Path
BASE=Path(__file__).resolve().parent/'visualization'
def build_html(result,boot=None):
    keys=('config','events','snapshots','resource_intervals','tasks','trucks','hive_moves','stages','sites','end')
    data={k:result[k] for k in keys}
    data['transport_ledger']=transport_ledger(result)
    data['scenario']=result.get('scenario')
    data['expansion']=result.get('expansion')
    data['retail']=result.get('retail')
    from analysis_core import run_id
    data['run_id']=run_id(result)
    data['boot']=boot or {}
    safe=json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False).replace('<','\\u003c').replace('\u2028','\\u2028').replace('\u2029','\\u2029')
    bundle=(BASE/'world.bundle.js').read_text(encoding='utf-8').replace('</script','<\\/script')
    return (BASE/'index.html').read_text(encoding='utf-8').replace('/* DATA */ null',safe).replace('/* BUNDLE */',bundle)
def render_3d(result,boot=None,height=800):
    import streamlit.components.v1 as components
    components.html(build_html(result,boot),height=height,scrolling=False)
