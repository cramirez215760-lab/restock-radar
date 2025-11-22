import json

def route_by_zip(store_zip, zip_map_path="zip_roles.json"):
    with open(zip_map_path, "r") as f:
        zip_roles = json.load(f)

    return zip_roles.get(store_zip, None)