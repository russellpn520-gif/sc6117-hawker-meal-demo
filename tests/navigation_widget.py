"""Send the same one-shot event as the glass navigation in Streamlit AppTest."""
import json

from streamlit.components.v2.bidi_component.main import _make_trigger_id


def navigation_widget(app):
    return next(component.proto for component in app.get("bidi_component")
                if component.proto.component_name == "meal_phone_nav")


def choose_page(app, page):
    widget_states = app._tree.get_widget_states()
    widget_states.widgets.add(id=_make_trigger_id(navigation_widget(app).id, "events"),
                              json_trigger_value=json.dumps([{"event": "navigate", "value": page}]))
    return app._run(widget_states)
