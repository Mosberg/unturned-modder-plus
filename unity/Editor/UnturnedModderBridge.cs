#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;

namespace UnturnedModder.U3SDK
{
    /// <summary>
    /// Editor bridge for Unturned Modder workflows in U3-SDK or a Workshop project (Unity 2022.3.62f3):
    /// - Preflight checks (steam_appid.txt, Linear color space, GameStartup.unity, Unturned tags/layers)
    /// - Item prefab setup (Tag Item, Layer 13, BoxCollider >= 0.2 m, Icon child)
    /// - Animal prefab setup + validation (vanilla Wolf layout: root Agent/24, Character subtree Entity/23 tag Animal)
    /// - Texture importer fix-up (sRGB on, CPU readable off, NPOT report)
    /// - Batch-mode MasterBundle build:
    ///   Unity.exe -batchmode -quit -projectPath . -executeMethod UnturnedModder.U3SDK.UnturnedModderBridge.BuildMasterBundleCli
    ///     -bundleFolder Assets/MyMod -bundleName my_mod.masterbundle -out C:/Mods/MyMod [-multiplatform]
    /// </summary>
    public static class UnturnedModderBridge
    {
        private const string ExpectedAppId = "304930";
        private const string Menu = "Window/Unturned/Unturned Modder/";
        private const int ItemLayer = 13, DebrisLayer = 12, EntityLayer = 23, AgentLayer = 24;
        private static readonly string[] AnimalClips = { "Idle", "Walk", "Run" };
        private static readonly string[] AnimalOptionalClips = { "Attack", "Eat", "Glance_0", "Glance_1", "Startle" };

        // ------------------------------------------------------------------ preflight
        [MenuItem(Menu + "1. Run Preflight Check", priority = 1)]
        public static void RunPreflightCheck()
        {
            var problems = Preflight();
            EditorUtility.DisplayDialog("Unturned Modder Preflight",
                problems.Count == 0
                    ? "Preflight passed. Keep Steam running with Unturned (304930) installed; close the Hierarchy window before Play on GameStartup.unity."
                    : string.Join("\n", problems.Take(12)) + (problems.Count > 12 ? "\n..." : ""), "OK");
        }

        public static List<string> Preflight()
        {
            var problems = new List<string>();
            string appIdPath = Path.Combine(Directory.GetCurrentDirectory(), "steam_appid.txt");
            if (File.Exists(appIdPath))
            {
                string appId = File.ReadAllText(appIdPath).Trim();
                if (appId != ExpectedAppId) problems.Add($"steam_appid.txt is '{appId}', expected {ExpectedAppId}.");
            }
            else if (File.Exists("Assets/GameStartup.unity"))
            {
                problems.Add("steam_appid.txt missing in the U3-SDK root.");
            }
            if (PlayerSettings.colorSpace != ColorSpace.Linear)
                problems.Add($"Color Space is {PlayerSettings.colorSpace}; Unturned uses Linear.");
            if (!Application.unityVersion.StartsWith("2022.3.62"))
                problems.Add($"Editor is {Application.unityVersion}; Unturned bundles target 2022.3.62f3.");
            foreach (var (layer, name) in new[] { (ItemLayer, "Item"), (DebrisLayer, "Debris"), (EntityLayer, "Entity"), (AgentLayer, "Agent") })
                if (LayerMask.LayerToName(layer) != name)
                    problems.Add($"Layer {layer} is '{LayerMask.LayerToName(layer)}', expected '{name}' (copy Unturned's ProjectSettings/TagManager.asset).");
            foreach (var tag in new[] { "Item", "Animal", "Agent", "Debris", "Enemy" })
                if (!UnityEditorInternal.InternalEditorUtility.tags.Contains(tag))
                    problems.Add($"Tag '{tag}' is not defined.");
            foreach (var p in problems) Debug.LogWarning("[UnturnedModder] " + p);
            if (problems.Count == 0) Debug.Log("[UnturnedModder] Preflight OK.");
            return problems;
        }

        // ------------------------------------------------------------------ items
        [MenuItem(Menu + "2. Configure Selected GameObject as Item Prefab", priority = 20)]
        public static void ConfigureSelectedAsItem()
        {
            GameObject go = Selection.activeGameObject;
            if (go == null) { EditorUtility.DisplayDialog("Unturned Modder", "Select a root GameObject first.", "OK"); return; }
            Undo.RegisterFullObjectHierarchyUndo(go, "Configure Unturned Item Prefab");
            go.layer = ItemLayer;
            TrySetTag(go, "Item");
            BoxCollider col = go.GetComponent<BoxCollider>() ?? Undo.AddComponent<BoxCollider>(go);
            Vector3 size = col.size;
            col.size = new Vector3(Mathf.Max(0.2f, size.x), Mathf.Max(0.2f, size.y), Mathf.Max(0.2f, size.z));
            if (go.transform.Find("Icon") == null)
            {
                var icon = new GameObject("Icon");
                Undo.RegisterCreatedObjectUndo(icon, "Create Icon Transform");
                icon.transform.SetParent(go.transform, false);
            }
            EditorUtility.SetDirty(go);
            Debug.Log($"[UnturnedModder] '{go.name}': Layer 13 Item, Tag Item, BoxCollider >= 0.2 m, child 'Icon'.");
        }

        // ------------------------------------------------------------------ animals
        [MenuItem(Menu + "3. Configure Selected as Animal Prefab (vanilla layout)", priority = 21)]
        public static void ConfigureSelectedAsAnimal()
        {
            GameObject go = Selection.activeGameObject;
            if (go == null) { EditorUtility.DisplayDialog("Unturned Modder", "Select the animal root first.", "OK"); return; }
            Undo.RegisterFullObjectHierarchyUndo(go, "Configure Unturned Animal Prefab");
            Transform character = go.transform.Find("Character");
            if (character == null)
            {
                character = new GameObject("Character").transform;
                Undo.RegisterCreatedObjectUndo(character.gameObject, "Create Character");
                character.SetParent(go.transform, false);
                // Move existing children (model, armature) under Character.
                foreach (Transform t in go.transform.Cast<Transform>().ToList())
                    if (t != character) t.SetParent(character, true);
            }
            if (character.Find("Skeleton") == null)
            {
                var sk = new GameObject("Skeleton");
                Undo.RegisterCreatedObjectUndo(sk, "Create Skeleton");
                sk.transform.SetParent(character, false);
                Debug.LogWarning("[UnturnedModder] Created empty Character/Skeleton: parent your armature/bones under it.");
            }
            if (character.GetComponent<Animation>() == null) Undo.AddComponent<Animation>(character.gameObject);
            if (go.GetComponent<CharacterController>() == null && go.GetComponent<Collider>() == null)
            {
                var b = Bounds(go);
                var cc = Undo.AddComponent<CharacterController>(go);
                cc.height = Mathf.Max(0.3f, b.size.y * 0.9f);
                cc.radius = Mathf.Clamp(Mathf.Min(b.size.x, b.size.z) * 0.4f, 0.15f, 1.6f);
                cc.center = new Vector3(0f, cc.height * 0.5f, 0f);
            }
            go.layer = AgentLayer;
            TrySetTag(go, "Agent");
            SetLayerTagRecursive(character.gameObject, EntityLayer, "Animal");
            EditorUtility.SetDirty(go);
            foreach (var p in ValidateAnimal(go)) Debug.LogWarning("[UnturnedModder] " + p);
            Debug.Log($"[UnturnedModder] '{go.name}' configured: root Agent(24)/Agent, Character subtree Entity(23)/Animal. " +
                      "Save it as Animal_Client / Animal_Server / Animal_Dedicated (+ Ragdoll) next to the .dat's mirror folder.");
        }

        [MenuItem(Menu + "4. Validate Selected Animal Prefab(s)", priority = 22)]
        public static void ValidateSelectedAnimals()
        {
            var report = new List<string>();
            foreach (var go in Selection.gameObjects)
            {
                var probs = ValidateAnimal(go);
                report.Add(probs.Count == 0 ? $"{go.name}: OK" : $"{go.name}:\n  - " + string.Join("\n  - ", probs));
            }
            string text = report.Count == 0 ? "Select prefab(s) first." : string.Join("\n", report);
            Debug.Log("[UnturnedModder] " + text);
            EditorUtility.DisplayDialog("Animal validation", text.Length > 1500 ? text.Substring(0, 1500) + "..." : text, "OK");
        }

        /// <summary>Checks a prefab against what Unturned's Animal/AnimalAsset/RagdollTool read (U3-SDK source).</summary>
        public static List<string> ValidateAnimal(GameObject go)
        {
            var p = new List<string>();
            bool ragdoll = go.name == "Ragdoll";
            bool dedicated = go.name == "Animal_Dedicated";
            if (!ragdoll && !new[] { "Animal_Client", "Animal_Server", "Animal_Dedicated" }.Contains(go.name))
                p.Add($"root is named '{go.name}'; the bundle must contain Animal_Client, Animal_Server, Animal_Dedicated (and Ragdoll).");
            if (ragdoll)
            {
                if (go.transform.Find("Skeleton") == null) p.Add("Ragdoll needs a direct child 'Skeleton' (pose is copied by bone name).");
                if (go.GetComponentInChildren<Rigidbody>() == null) p.Add("Ragdoll has no Rigidbody (vanilla puts one on Skeleton).");
                return p;
            }
            if (go.layer != AgentLayer) p.Add($"root layer {go.layer}; vanilla uses 24 Agent.");
            if (go.name == "Animal_Server" || dedicated)
                if (go.GetComponent<CharacterController>() == null) p.Add("server/dedicated root needs a CharacterController.");
            if (dedicated) return p;
            var character = go.transform.Find("Character");
            if (character == null) { p.Add("missing child 'Character'."); return p; }
            var anim = character.GetComponent<Animation>();
            if (anim == null) p.Add("Character has no legacy Animation component.");
            else
            {
                foreach (var c in AnimalClips) if (anim.GetClip(c) == null) p.Add($"missing clip '{c}'.");
                foreach (var c in AnimalOptionalClips)
                    if (anim.GetClip(c) == null && anim.GetClip(c + "_0") == null) p.Add($"no clip '{c}' (dat *_Anim_Variants must match).");
                foreach (AnimationState st in anim)
                    if (st.clip != null && !st.clip.legacy) p.Add($"clip '{st.name}' is not legacy (set Rig > Animation Type: Legacy).");
            }
            if (character.Find("Skeleton") == null) p.Add("missing Character/Skeleton.");
            foreach (var r in go.GetComponentsInChildren<Renderer>(true))
                if (r.gameObject.layer == AgentLayer) p.Add($"renderer '{r.name}' is on layer Agent (24): it will be INVISIBLE in game; use Entity (23).");
            bool hit = false;
            foreach (var c in character.GetComponentsInChildren<Collider>(true))
                if (c.CompareTag("Animal")) hit = true;
            if (!hit) p.Add("no collider tagged 'Animal' under Character: bullets/melee can't hit it.");
            return p;
        }

        // ------------------------------------------------------------------ textures
        [MenuItem(Menu + "5. Fix Texture Importers in Selected Folder", priority = 40)]
        public static void FixTextures()
        {
            string folder = SelectedFolder();
            if (folder == null) { EditorUtility.DisplayDialog("Unturned Modder", "Select a folder in the Project window.", "OK"); return; }
            int changed = 0;
            var npot = new List<string>();
            foreach (var guid in AssetDatabase.FindAssets("t:Texture2D", new[] { folder }))
            {
                string path = AssetDatabase.GUIDToAssetPath(guid);
                if (!(AssetImporter.GetAtPath(path) is TextureImporter ti)) continue;
                bool isNormal = ti.textureType == TextureImporterType.NormalMap;
                bool clothing = path.ToLowerInvariant().Contains("shirt") || path.ToLowerInvariant().Contains("pants");
                bool dirty = false;
                if (!isNormal && !ti.sRGBTexture && ti.textureType == TextureImporterType.Default) { ti.sRGBTexture = true; dirty = true; }
                if (ti.isReadable && !clothing) { ti.isReadable = false; dirty = true; }
                var tex = AssetDatabase.LoadAssetAtPath<Texture2D>(path);
                if (tex != null && (!Mathf.IsPowerOfTwo(tex.width) || !Mathf.IsPowerOfTwo(tex.height))) npot.Add($"{path} ({tex.width}x{tex.height})");
                if (dirty) { ti.SaveAndReimport(); changed++; }
            }
            Debug.Log($"[UnturnedModder] Texture importers updated: {changed}. NPOT textures ({npot.Count}): " + string.Join(", ", npot));
        }

        // ------------------------------------------------------------------ guid
        [MenuItem(Menu + "6. Copy Fresh 32-Char Unturned GUID", priority = 60)]
        public static void CopyFreshGuid()
        {
            string guid = Guid.NewGuid().ToString("N");
            EditorGUIUtility.systemCopyBuffer = guid;
            Debug.Log($"[UnturnedModder] Copied new Unturned GUID: {guid}");
        }

        // ------------------------------------------------------------------ bundles
        [MenuItem(Menu + "7. Build MasterBundle from Selected Folder...", priority = 80)]
        public static void BuildSelectedFolder()
        {
            string folder = SelectedFolder();
            if (folder == null) { EditorUtility.DisplayDialog("Unturned Modder", "Select the bundle's root folder (its Asset_Prefix).", "OK"); return; }
            string outDir = EditorUtility.OpenFolderPanel("Output folder (contains MasterBundle.dat)", "", "");
            if (string.IsNullOrEmpty(outDir)) return;
            string name = Path.GetFileName(folder).ToLowerInvariant() + ".masterbundle";
            BuildMasterBundle(folder, name, outDir, false);
        }

        /// <summary>Batch entry point; see class summary for arguments.</summary>
        public static void BuildMasterBundleCli()
        {
            string folder = Arg("-bundleFolder"), name = Arg("-bundleName"), outDir = Arg("-out");
            bool multi = Environment.GetCommandLineArgs().Contains("-multiplatform");
            if (folder == null || name == null || outDir == null)
            {
                Debug.LogError("[UnturnedModder] usage: -bundleFolder Assets/X -bundleName x.masterbundle -out <dir> [-multiplatform]");
                EditorApplication.Exit(2);
                return;
            }
            bool ok = BuildMasterBundle(folder, name, outDir, multi);
            if (Application.isBatchMode) EditorApplication.Exit(ok ? 0 : 1);
        }

        public static bool BuildMasterBundle(string folder, string bundleName, string outDir, bool multiplatform)
        {
            if (!bundleName.EndsWith(".masterbundle")) bundleName += ".masterbundle";
            var assets = AssetDatabase.FindAssets("", new[] { folder })
                .Select(AssetDatabase.GUIDToAssetPath)
                .Where(p => !AssetDatabase.IsValidFolder(p) && !p.EndsWith(".cs"))
                .Distinct().ToArray();
            if (assets.Length == 0) { Debug.LogError($"[UnturnedModder] No assets under {folder}."); return false; }
            Directory.CreateDirectory(outDir);
            var opts = BuildAssetBundleOptions.DisableLoadAssetByFileName | BuildAssetBundleOptions.DisableLoadAssetByFileNameWithExtension;
            var targets = new List<(BuildTarget, string)> { (BuildTarget.StandaloneWindows64, bundleName) };
            if (multiplatform)
            {
                string stem = bundleName.Substring(0, bundleName.Length - ".masterbundle".Length);
                targets.Insert(0, (BuildTarget.StandaloneLinux64, stem + "_linux.masterbundle"));
                targets.Insert(0, (BuildTarget.StandaloneOSX, stem + "_mac.masterbundle"));
            }
            foreach (var (target, file) in targets)
            {
                var build = new AssetBundleBuild { assetBundleName = file, assetNames = assets };
                var m = BuildPipeline.BuildAssetBundles(outDir, new[] { build }, opts, target);
                if (m == null) { Debug.LogError($"[UnturnedModder] Build failed for {target}."); return false; }
            }
            string stray = Path.Combine(outDir, Path.GetFileName(outDir.TrimEnd('/', '\\')));
            foreach (var f in new[] { stray, stray + ".manifest" }) if (File.Exists(f)) File.Delete(f);
            if (!File.Exists(Path.Combine(outDir, "MasterBundle.dat")))
                File.WriteAllText(Path.Combine(outDir, "MasterBundle.dat"),
                    $"Asset_Bundle_Name {bundleName}\nAsset_Prefix {folder}\nAsset_Bundle_Version 6\n");
            Debug.Log($"[UnturnedModder] Built {bundleName} ({assets.Length} assets) -> {outDir}" +
                      (multiplatform ? " (+ mac/linux; use the SDK's Master Bundle Tool for the .hash file)" : " (Windows only: fine for singleplayer/Sandbox)"));
            return true;
        }

        // ------------------------------------------------------------------ helpers
        private static string Arg(string name)
        {
            var a = Environment.GetCommandLineArgs();
            int i = Array.IndexOf(a, name);
            return i >= 0 && i + 1 < a.Length ? a[i + 1] : null;
        }

        private static string SelectedFolder()
        {
            foreach (var o in Selection.GetFiltered<UnityEngine.Object>(SelectionMode.Assets))
            {
                string p = AssetDatabase.GetAssetPath(o);
                if (AssetDatabase.IsValidFolder(p)) return p;
            }
            return null;
        }

        private static void TrySetTag(GameObject go, string tag)
        {
            try { go.tag = tag; }
            catch (UnityException) { Debug.LogWarning($"[UnturnedModder] Tag '{tag}' is not defined; copy Unturned's TagManager.asset."); }
        }

        private static void SetLayerTagRecursive(GameObject go, int layer, string tag)
        {
            go.layer = layer;
            TrySetTag(go, tag);
            foreach (Transform t in go.transform) SetLayerTagRecursive(t.gameObject, layer, tag);
        }

        private static Bounds Bounds(GameObject go)
        {
            var b = new Bounds(go.transform.position, Vector3.zero);
            foreach (var r in go.GetComponentsInChildren<Renderer>()) b.Encapsulate(r.bounds);
            return b;
        }
    }
}
#endif
