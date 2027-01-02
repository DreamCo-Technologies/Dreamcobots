extends SceneTree

func _initialize():
    var catalogue = JSON.parse_string(FileAccess.get_file_as_string("res://master_asset_catalog.json"))
    var verified = 0
    for asset in catalogue.assets:
        var scene = load("res://" + asset.files.tscn.path)
        if scene == null or not scene is PackedScene:
            push_error("Cannot load " + asset.asset_id)
            quit(1)
            return
        var prop = scene.instantiate()
        var meshes = prop.find_children("*", "MeshInstance3D", true, false)
        if meshes.size() == 0:
            push_error("No visible mesh " + asset.asset_id)
            prop.free()
            quit(1)
            return
        var found = false
        for item in meshes:
            if item.mesh == null:
                continue
            for i in range(item.mesh.get_surface_count()):
                var material = item.mesh.surface_get_material(i)
                if material is StandardMaterial3D and material.albedo_texture != null:
                    found = true
        if not found:
            push_error("Missing material texture " + asset.asset_id)
            prop.free()
            quit(1)
            return
        if asset.collision == "static_bounding_box" and prop.find_children("*", "CollisionShape3D", true, false).size() != 1:
            push_error("Missing static shape " + asset.asset_id)
            prop.free()
            quit(1)
            return
        prop.free()
        verified += 1
    print("Instantiated visible textured Godot props: ", verified)
    quit(0)
