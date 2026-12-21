// Sky-only overlay. Install this component on one perspective camera per view.
using System;
using UnityEngine;
using UnityEngine.Rendering;

namespace Kivotos.Sky
{
    [ExecuteAlways, DisallowMultipleComponent, RequireComponent(typeof(Camera))]
    [AddComponentMenu("Kivotos/Sky Halo")]
    public sealed class KivotosSkyHalo : MonoBehaviour
    {
        [Header("Placement")]
        [Tooltip("Assign a Transform at the top of the landmark.")]
        public Transform towerTip;
        [Tooltip("For custom scenes, one meter in your project's world units.")]
        [Min(0.0001f)] public float unitsPerMeter = 1;
        [Min(1)] public float heightAboveTip = 108.2527f;
        [Min(1)] public float mainRadius = 148;
        [Range(-180, 180)] public float bearing = 0;

        [Header("Orbit - one game hour per minute")]
        [Tooltip("Real seconds in one game day. At 1440 the sky turns 15 degrees per minute.")]
        [Min(1)] public float revolutionSeconds = 1440f;
        [Tooltip("One orbit every 24 minutes and one spin every 12 minutes at 1.")]
        [Range(-12, 12)] public float speed = 1;
        [Range(0, 1)] public float phaseOffset;
        public bool animate = true;
        [Tooltip("Keep the orbital clock independent of game time scaling. Animate pauses it separately.")]
        public bool useUnscaledTime = true;

        [Header("Day sky")]
        public enum Palette { Day, Dusk, Night, Custom }
        public Palette palette = Palette.Day;
        [ColorUsage(false, true)] public Color customRings = new Color(0.32f, 1.25f, 1.22f);
        [ColorUsage(false, true)] public Color customFlare = new Color(1.85f, 1.05f, 1.50f);
        [Range(0, 1)] public float opacity = 1;
        [Range(0.2f, 4)] public float lineWeight = 0.76f;
        [Range(0, 1)] public float primary = 0.76f;
        [Range(0, 1)] public float nearGroups = 0.75f;
        [Range(0, 1)] public float skyOrbits = 0.955f;
        [Range(0, 1)] public float longArcs = 0.88f;
        [Range(0, 2)] public float markers = 1.16f;
        [Range(0, 1)] public float column = 0.4f;
        [Range(0, 1)] public float starlight = 0.096f;
        [Range(0, 1)] public float crownGlint = 0.56f;
        [Tooltip("Optional override. The supplied shader is loaded from Resources by default.")]
        public Shader overlayShader;

        Camera view;
        Material runtime;
        Mesh shell;
        double turns;
        int updatedFrame = -1;

        void OnEnable()
        {
            view = GetComponent<Camera>();
            turns = 0;
            updatedFrame = -1;
            CreateResources();
        }

        void CreateResources()
        {
            Shader shader = overlayShader ? overlayShader : Resources.Load<Shader>("KivotosSkyHalo");
            if (!shader || !shader.isSupported)
            {
                Debug.LogError("The Kivotos sky overlay shader is missing or unsupported.", this);
                return;
            }
            runtime = new Material(shader) { hideFlags = HideFlags.HideAndDontSave };
            shell = new Mesh { name = "Kivotos Sky Shell", hideFlags = HideFlags.HideAndDontSave };
            shell.vertices = new[]
            {
                new Vector3(-1,-1,-1), new Vector3(1,-1,-1), new Vector3(1,1,-1), new Vector3(-1,1,-1),
                new Vector3(-1,-1, 1), new Vector3(1,-1, 1), new Vector3(1,1, 1), new Vector3(-1,1, 1)
            };
            shell.triangles = new[]
            {
                0,2,1, 0,3,2, 4,5,6, 4,6,7, 0,4,7, 0,7,3,
                1,2,6, 1,6,5, 0,1,5, 0,5,4, 3,7,6, 3,6,2
            };
            shell.bounds = new Bounds(Vector3.zero, Vector3.one * 4);
            shell.UploadMeshData(true);
        }

        void UpdateColors()
        {
            Color rings, light;
            switch (palette)
            {
                case Palette.Dusk:
                    rings = new Color(1.45f, 0.859f, 0.338f);
                    light = new Color(2.16f, 1.28f, 0.591f);
                    break;
                case Palette.Night:
                    rings = new Color(0.16f, 0.29f, 0.755f);
                    light = new Color(0.73f, 0.56f, 1.80f);
                    break;
                case Palette.Custom:
                    rings = customRings;
                    light = customFlare;
                    break;
                default:
                    rings = new Color(0.32f, 1.25f, 1.22f);
                    light = new Color(1.85f, 1.05f, 1.50f);
                    break;
            }
            runtime.SetVector("_KvInk", (Vector4)rings);
            runtime.SetVector("_KvFlare", (Vector4)light);
        }

        [ContextMenu("Reset phase")]
        public void ResetPhase() => turns = 0;

        [ContextMenu("Restore one game hour per minute")]
        public void RestoreSolarRate()
        {
            revolutionSeconds = 1440f;
            useUnscaledTime = true;
            speed = 1f;
            animate = true;
        }

        void LateUpdate()
        {
            bool draw = runtime && shell && view && view.isActiveAndEnabled &&
                        !view.orthographic && opacity > 0 && towerTip;
            int layer = gameObject.layer;
            if (view && (view.cullingMask & (1 << layer)) == 0)
            {
                layer = 0;
                while (layer < 32 && (view.cullingMask & (1 << layer)) == 0) ++layer;
            }
            draw &= layer < 32;
            if (!draw) return;
            if (animate && Application.isPlaying && updatedFrame != Time.frameCount)
            {
                float dt = useUnscaledTime ? Time.unscaledDeltaTime : Time.deltaTime;
                turns += (double)dt * speed / Mathf.Max(1, revolutionSeconds);
                turns -= Math.Floor(turns);
                updatedFrame = Time.frameCount;
            }
            Vector3 tip = towerTip.position;
            float scale = Mathf.Max(0.0001f, unitsPerMeter);
            runtime.SetVector("_KvTip", new Vector4(tip.x, tip.y, tip.z, 1 / scale));
            runtime.SetVector("_KvAxes", new Vector4(1, 0, 0, 1));
            runtime.SetVector("_KvPlane", new Vector4(mainRadius, heightAboveTip, bearing * Mathf.Deg2Rad,
                Mathf.Repeat((float)turns + phaseOffset, 1) * (2 * Mathf.PI)));
            runtime.SetVector("_KvGain", new Vector4(primary, nearGroups, skyOrbits, longArcs));
            runtime.SetVector("_KvLight", new Vector4(column, starlight, crownGlint, markers));
            runtime.SetVector("_KvBrush", new Vector4(lineWeight, opacity, 0, 0));
            UpdateColors();
            // Only the CPU culling bounds follow the camera. The shader pushes the
            // shell to the far depth, keeping geometry and alpha cutouts in front.
            float size = Mathf.Max(1, view.nearClipPlane * 2);
            var matrix = Matrix4x4.TRS(view.transform.position, Quaternion.identity, Vector3.one * size);
            Graphics.DrawMesh(shell, matrix, runtime, layer, view, 0, null,
                ShadowCastingMode.Off, false, null, LightProbeUsage.Off, null);
        }

        void OnDisable()
        {
            Release(runtime);
            Release(shell);
            runtime = null;
            shell = null;
        }

        static void Release(UnityEngine.Object value)
        {
            if (!value) return;
            if (Application.isPlaying) Destroy(value);
            else DestroyImmediate(value);
        }
    }
}
