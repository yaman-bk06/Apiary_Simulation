"""Run with python check_panel.py. Optional --full runs 300 real pairs."""
import sys
from pathlib import Path

def main():
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_file(str(Path(__file__).with_name('app.py').resolve()),default_timeout=1200).run()
    assert not app.exception,app.exception
    app.button(key='sc_toggle').click().run()
    app.radio(key='decision').set_value('S4')
    app.selectbox(key='yield_mode').select('poor')
    app.selectbox(key='warm').select('0')
    app.toggle(key='incident').set_value(False)
    app.toggle(key='winter').set_value(False)
    app.run()
    app.button(key='watch_scenario').click().run()
    assert not app.exception,app.exception
    assert app.session_state.r['config']['storage_capacity']==1600
    assert app.session_state.boot['scenarioStart']
    if '--full' in sys.argv:
        app.button(key='compare_300').click().run()
        assert not app.exception,app.exception
        plan,seed,values,raw=app.session_state.comparison
        assert len(raw)==300 and len({x[0] for x in raw})==300
        assert values[1]['added_cost']==480 and values[0]['added_cost']==0
        assert any('scenario-result' in x.value and '<table' in x.value for x in app.sidebar.markdown)
    app.button(key='sc_toggle').click().run()
    app.button(key='sc_toggle').click().run()
    assert app.radio(key='decision').value=='S4' and not app.exception
    print('Panel check passed')

if __name__=='__main__':main()
