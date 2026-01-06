import xml.etree.ElementTree as ET
import json


# --------------------------
# Helper Functions
# --------------------------
def _get_field(model, name):
    """
    Extracts:  <field name='X'><value>TEXT</value></field>
    """
    f = model.find(f"field[@name='{name}']/value")
    return f.text.strip() if f is not None and f.text else None


def _get_multifield(model, name):
    """
    Extracts multiField arrays:
    <multiField name="Permissions">
        <value>Audio</value>
        <value>Network</value>
    </multiField>
    """
    values = []
    block = model.find(f"multiField[@name='{name}']")
    if block is not None:
        for v in block.findall("value"):
            if v.text:
                values.append(v.text.strip())
    return values


# --------------------------
# INSTALLED APPLICATION PARSER
# --------------------------
def parse_installed_applications_json(db, content, filename, user_id, ufdr_id):
    """
    Wrapper to parse installed_apps.json uploaded in UFDR ingestion.
    Follows the same pattern as other *_json parsers.
    """
    try:
        data = json.loads(content.decode("utf-8", errors="ignore"))
    except Exception as e:
        raise Exception(f"Failed to parse installed_apps JSON: {e}")

    from app.db import models

    for app_item in data:
        record = models.InstalledApplication(
            ufdr_id=ufdr_id,
            uploaded_by_id=user_id,
            filename=filename,

            app_id=app_item.get("id"),
            name=app_item.get("name"),
            version=app_item.get("version"),
            identifier=app_item.get("identifier"),
            purchase_date=app_item.get("purchase_date"),

            permissions=json.dumps(app_item.get("permissions", [])),
            categories=json.dumps(app_item.get("categories", [])),
            directories=json.dumps(app_item.get("directories", [])),

            decoding_status=app_item.get("decoding_status"),
            is_emulatable=app_item.get("is_emulatable"),
            operation_mode=app_item.get("operation_mode"),
        )

        db.add(record)

    db.commit()


# --------------------------
# PUBLIC PARSE ENTRYPOINT
# --------------------------
def parse(xml_path: str):
    """
    Loads XML and returns installed application list.
    (Used in ingestion router)
    """
    tree = ET.parse(xml_path)
    root = tree.getroot()

    return parse_installed_applications(root)
