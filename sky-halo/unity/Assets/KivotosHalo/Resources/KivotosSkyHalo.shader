Shader "Kivotos/Orbital Sky Overlay"
{
    SubShader
    {
        Tags { "Queue"="Transparent-490" "RenderType"="Transparent"
               "IgnoreProjector"="True" "DisableBatching"="True" }
        Pass
        {
            Name "OrbitalSky"
            Cull Off
            ZWrite Off
            ZTest LEqual
            ColorMask RGB
            // Screen blend. White clouds can naturally conceal the thin lines.
            Blend One OneMinusSrcColor

            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma target 3.5
            #include "UnityCG.cginc"

            CBUFFER_START(UnityPerMaterial)
            float4 _KvTip, _KvAxes, _KvPlane, _KvGain, _KvLight, _KvBrush, _KvInk, _KvFlare;
            CBUFFER_END

            struct Vertex
            {
                float4 position : POSITION;
            };

            struct Varying
            {
                float4 position : SV_POSITION;
                float3 ray : TEXCOORD0;
            };

            Varying Vert(Vertex v)
            {
                Varying o;
                // Pure rotation keeps the sky centered even at large world coordinates.
                float3 eyeDirection = mul((float3x3)UNITY_MATRIX_V, v.position.xyz);
                o.position = mul(UNITY_MATRIX_P, float4(eyeDirection, 1.0));
                #if defined(UNITY_REVERSED_Z)
                    o.position.z = 0.0;
                #else
                    o.position.z = o.position.w;
                #endif
                o.ray = v.position.xyz;
                return o;
            }

            float3 CitySpace(float3 v)
            {
                return float3(dot(v.xz, _KvAxes.xy), dot(v.xz, _KvAxes.zw), v.y);
            }

            float2 Spin(float2 p, float angle)
            {
                float s, c;
                sincos(angle, s, c);
                return float2(c * p.x + s * p.y, c * p.y - s * p.x);
            }

            float2 Unit(float2 p) { return p * rsqrt(max(dot(p, p), 1e-12)); }
            float3 SafeDirection(float3 p) { return p * rsqrt(max(dot(p, p), 1e-12)); }
            float Sq(float x) { return x * x; }
            float Bell(float x) { return exp2(-1.44269504 * x * x); }

            // Project a local radial normal through the horizontal orbital plane.
            // The angular pen width is stable even for tracks close to the horizon.
            struct Orbit
            {
                float radius;
                float nib;
                float pixel;
            };

            Orbit Metric(float2 p, float2 slope, float angularWidth, float angularPixel)
            {
                Orbit m;
                m.radius = length(p);
                float stretch = sqrt(1.0 + Sq(dot(Unit(p), slope)));
                m.pixel = max(1e-7, angularPixel * stretch);
                m.nib = max(1e-7, angularWidth * stretch);
                return m;
            }

            float Stroke(Orbit m, float radius, float weight)
            {
                float ideal = m.nib * weight;
                float aa = max(ideal, m.pixel * 0.53);
                float x = (m.radius - radius) / aa;
                return (0.912 * Bell(x) + 0.088 * Bell(x / 3.1)) * (ideal / aa);
            }

            float Filled(Orbit m, float size)
            {
                float w = max(m.pixel, m.nib * 1.6);
                return saturate(0.5 + (size - m.radius) / w);
            }

            float TrackFull(Orbit m, float r)
            {
                float result = 0.0;
                result = max(result, Stroke(m, r * 0.265, 0.64));
                result = max(result, Stroke(m, r * 0.293, 0.74));
                result = max(result, Stroke(m, r * 0.3025, 0.82));
                result = max(result, Stroke(m, r * 0.446, 0.85));
                result = max(result, Stroke(m, r * 0.485, 0.96));
                result = max(result, Stroke(m, r * 1.0, 1.21));
                return result;
            }

            float TrackDouble(Orbit m, float r)
            {
                float result = 0.0;
                result = max(result, Stroke(m, r * 0.926, 0.79));
                result = max(result, Stroke(m, r * 1.0, 0.98));
                return result;
            }

            float TrackNested(Orbit m, float r)
            {
                float result = 0.0;
                result = max(result, Stroke(m, r * 0.291, 0.72));
                result = max(result, Stroke(m, r * 0.452, 0.79));
                result = max(result, Stroke(m, r * 0.481, 0.94));
                result = max(result, Stroke(m, r * 1.0, 1.04));
                return result;
            }

            float TrackSingle(Orbit m, float r)
            {
                float result = 0.0;
                result = max(result, Stroke(m, r * 1.0, 0.73));
                return result;
            }

            float Jewel(float2 p, float2 slope, float nib, float pixel, float radius, float angle)
            {
                float2 local = Spin(p, angle);
                float2 v = Spin(slope, angle);
                Orbit a = Metric(local - float2(radius, 0.0), v, nib, pixel);
                Orbit b = Metric(local - radius * float2(0.9971888, 0.0749297), v, nib, pixel);
                return max(Stroke(a, radius * 0.024, 1.05), Filled(b, radius * 0.008));
            }

            float Markers(float2 p, float2 slope, float nib, float pixel)
            {
                float result = 0.0;
                result = max(result, Stroke(Metric(p - float2(-0.942641, 0.333807), slope, nib, pixel), 0.033, 1.12));
                result = max(result, Filled(Metric(p - float2(-0.916363, 0.400349), slope, nib, pixel), 0.0061));
                result = max(result, Stroke(Metric(p - float2(0.996195, 0.087156), slope, nib, pixel), 0.0194, 0.87));
                result = max(result, Filled(Metric(p - float2(0.999391, 0.034899), slope, nib, pixel), 0.0048));
                result = max(result, Stroke(Metric(p - float2(-0.469472, -0.882948), slope, nib, pixel), 0.0095, 0.91));
                result = max(result, Stroke(Metric(p - float2(0.208798, -0.437754), slope, nib, pixel), 0.0178, 0.96));
                result = max(result, Filled(Metric(p - float2(0.247613, -0.417028), slope, nib, pixel), 0.0064));
                result = max(result, Filled(Metric(p - float2(-0.10976, -0.271665), slope, nib, pixel), 0.00675));
                result = max(result, Filled(Metric(p - float2(0.10976, 0.271665), slope, nib, pixel), 0.0079));
                return result * 1.18 * _KvLight.w;
            }

            float Neighbors(float2 p, float2 slope, float nib, float pixel)
            {
                float result = 0.0;
                // Eastern Companion
                float2 local0 = p - float2(0.48709, 1.041618);
                float track0 = TrackFull(Metric(local0, slope, nib, pixel), 0.493);
                float mark0 = Jewel(local0, slope, nib, pixel, 0.493, _KvPlane.w + 0.640000000);
                result = max(result, 0.72 * max(track0, mark0 * _KvLight.w));
                // West Arc
                float2 local1 = p - float2(-0.800366, -0.941203);
                float track1 = TrackDouble(Metric(local1, slope, nib, pixel), 0.522);
                float mark1 = Jewel(local1, slope, nib, pixel, 0.522, _KvPlane.w + 3.039963230);
                result = max(result, 0.62 * max(track1, mark1 * _KvLight.w));
                // North Satellite
                float2 local2 = p - float2(0.076993, -1.388045);
                float track2 = TrackFull(Metric(local2, slope, nib, pixel), 0.457);
                float mark2 = Jewel(local2, slope, nib, pixel, 0.457, _KvPlane.w + 5.439926460);
                result = max(result, 0.58 * max(track2, mark2 * _KvLight.w));
                // High Meridian
                float2 local3 = p - float2(1.606688, -0.406495);
                float track3 = TrackDouble(Metric(local3, slope, nib, pixel), 0.361);
                float mark3 = Jewel(local3, slope, nib, pixel, 0.361, _KvPlane.w + 7.839889690);
                result = max(result, 0.41 * max(track3, mark3 * _KvLight.w));
                // Glancing Arc
                float2 local4 = p - float2(-1.438615, -0.192935);
                float track4 = TrackSingle(Metric(local4, slope, nib, pixel), 0.394);
                float mark4 = Jewel(local4, slope, nib, pixel, 0.394, _KvPlane.w + 10.239852920);
                result = max(result, 0.46 * max(track4, mark4 * _KvLight.w));
                // Outer Drift
                float2 local5 = p - float2(1.72512, 1.035693);
                float track5 = TrackDouble(Metric(local5, slope, nib, pixel), 0.47);
                float mark5 = Jewel(local5, slope, nib, pixel, 0.47, _KvPlane.w + 12.639816150);
                result = max(result, 0.36 * max(track5, mark5 * _KvLight.w));
                // Little Moon
                float2 local6 = p - float2(0.641367, 0.570335);
                float track6 = TrackSingle(Metric(local6, slope, nib, pixel), 0.098);
                float mark6 = Jewel(local6, slope, nib, pixel, 0.098, _KvPlane.w + 15.039779380);
                result = max(result, 0.48 * max(track6, mark6 * _KvLight.w));
                // Polar Echo
                float2 local7 = p - float2(-0.657623, 0.861253);
                float track7 = TrackSingle(Metric(local7, slope, nib, pixel), 0.197);
                float mark7 = Jewel(local7, slope, nib, pixel, 0.197, _KvPlane.w + 17.439742610);
                result = max(result, 0.39 * max(track7, mark7 * _KvLight.w));
                // Western Echo
                float2 local8 = p - float2(-0.320368, -1.034297);
                float track8 = TrackSingle(Metric(local8, slope, nib, pixel), 0.13);
                float mark8 = Jewel(local8, slope, nib, pixel, 0.13, _KvPlane.w + 19.839705840);
                result = max(result, 0.36 * max(track8, mark8 * _KvLight.w));
                // Crown Echo
                float2 local9 = p - float2(0.390769, -1.579067);
                float track9 = TrackDouble(Metric(local9, slope, nib, pixel), 0.219);
                float mark9 = Jewel(local9, slope, nib, pixel, 0.219, _KvPlane.w + 22.239669070);
                result = max(result, 0.36 * max(track9, mark9 * _KvLight.w));
                return result;
            }

            // One evaluation represents the nearest member of a whole belt.
            // The radii leave space between each complete circle and its sector seam.
            float Belt(float2 p, float2 slope, float nib, float pixel, float count,
                       float distanceToAxis, float size, float offset, float2 pivot,
                       float variation, float markerAngle, bool nested)
            {
                p -= pivot;
                float stepAngle = 6.28318530718 / count;
                float azimuth = atan2(p.y, p.x + 1e-9);
                float sector = floor((azimuth - offset) / stepAngle + 0.5) * stepAngle + offset;
                float2 q = Spin(p, sector) - float2(distanceToAxis, 0.0);
                float2 v = Spin(slope, sector);
                float r = size * (1.0 + variation * sin(sector * 2.0 + 0.42));
                Orbit m = Metric(q, v, nib, pixel);
                float lines = nested ? TrackNested(m, r) : TrackDouble(m, r);
                float mark = Jewel(q, v, nib, pixel, r, markerAngle + _KvPlane.w);
                return max(lines, mark * 1.32 * _KvLight.w);
            }

            float Arc(float2 p, float2 slope, float nib, float pixel,
                      float radius, float weight, float2 pivot, float offset)
            {
                p -= pivot;
                Orbit m = Metric(p, slope, nib, pixel);
                float mark = Jewel(p, slope, nib, pixel, radius, offset + _KvPlane.w);
                return max(Stroke(m, radius, weight), mark * _KvLight.w);
            }

            float OuterSky(float2 p, float2 slope, float nib, float pixel)
            {
                float belts = 0.0, arcs = 0.0;
                // Inner sky
                belts = max(belts, 0.69 * Belt(p, slope, nib, pixel, 5.0, 2.47, 1.085, 0.296705973, float2(-0.201, 0.124), 0.145, 0.243, true));
                // Island sky
                belts = max(belts, 0.63 * Belt(p, slope, nib, pixel, 7.0, 3.71, 1.24, 0.663225116, float2(0.36, -0.215), 0.128, 1.614, false));
                // Sea sky
                belts = max(belts, 0.71 * Belt(p, slope, nib, pixel, 6.0, 6.06, 2.29, 0.06981317, float2(0.57, 0.55), 0.146, 2.985, true));
                // Horizon sky
                belts = max(belts, 0.71 * Belt(p, slope, nib, pixel, 8.0, 9.73, 2.88, 0.226892803, float2(-0.75, -0.48), 0.095, 4.356, false));
                arcs = max(arcs, 0.6 * Arc(p, slope, nib, pixel, 2.198, 1.16, float2(0.09, 0.225), -0.662));
                arcs = max(arcs, 0.66 * Arc(p, slope, nib, pixel, 4.568, 1.29, float2(-0.517, 0.237), 1.768));
                arcs = max(arcs, 0.62 * Arc(p, slope, nib, pixel, 7.936, 1.17, float2(0.804, -0.33), 4.198));
                return max(belts * _KvGain.z, arcs * _KvGain.w);
            }

            float Field(float3 eye, float3 dir, float pixelAngle)
            {
                float radius = max(1.0, _KvPlane.x);
                float rise = _KvPlane.y - eye.z;
                if (rise <= 0.0 || dir.z <= 0.046) return 0.0;
                // The center orbits once. Marker motion adds one relative turn for two world turns.
                float bearing = _KvPlane.z + _KvPlane.w;
                float travel = rise / dir.z;
                float2 p = Spin((eye.xy + dir.xy * travel) / radius, bearing);
                float2 slope = Spin(dir.xy / dir.z, bearing);
                float k = _KvBrush.x * (0.62 + 0.38 * smoothstep(0.2, 0.91, dir.z));
                float nib = 0.00092 * (travel / radius) * k;
                float pixel = pixelAngle * (travel / radius);
                float primary = TrackFull(Metric(p, slope, nib, pixel), 1.0);
                float marks = Markers(Spin(p, _KvPlane.w), Spin(slope, _KvPlane.w), nib, pixel);
                float nearSky = Neighbors(p, slope, nib, pixel) * _KvGain.y;
                float farSky = OuterSky(p, slope, nib, pixel);
                float aligned = dot(Unit(-eye.xy), dir.xy);
                float depth = smoothstep(2.37, 4.96, travel / radius);
                float veil = 1.0 - depth * (0.074 + 0.415 * smoothstep(0.69, 0.97, aligned));
                float face = max(max(primary, marks), max(nearSky, farSky * veil));
                float haze = smoothstep(0.046, 0.187, dir.z) * smoothstep(0.0, 18.0, rise);
                return face * haze * (0.684 + 0.316 * smoothstep(0.22, 0.85, dir.z)) * _KvGain.x;
            }

            float2 Sighting(float3 dir, float3 target)
            {
                float3 right = SafeDirection(cross(target, float3(0,0,1)));
                float3 up = cross(right, target);
                return float2(dot(dir, right), dot(dir, up));
            }

            float3 TowerLight(float3 eye, float3 dir, float pixelAngle)
            {
                float2 lateral = Unit(dir.xy);
                float lengthXY = length(dir.xy);
                float forward = -dot(eye.xy, lateral);
                float crossAxis = dot(eye.xy, float2(lateral.y, -lateral.x));
                float travel = max(0.0001, forward / max(lengthXY, 1e-5));
                float h = max(1.0, _KvPlane.y);
                float z = travel * dir.z + eye.z;
                float start = z - 2.65;
                float gate = smoothstep(1.4, 9.0, forward) * smoothstep(0.03, 0.2, lengthXY);
                gate *= smoothstep(0.0, 1.15, start) * (1.0 - smoothstep(1.14 * h, 2.42 * h, z));
                float nib = max(0.001, _KvBrush.x * (travel * 0.00084 + 0.022));
                float width = max(nib, 0.5 * travel * pixelAngle);
                float veil = 0.005 + saturate(start * 0.33) * (travel * 0.00148 + 0.514);
                float beam = 0.8 * Bell(crossAxis / width) * nib / width;
                beam += Bell(crossAxis / veil) * (0.094 + 0.124 * (1.0 - smoothstep(1.0, 34.0, start)));
                beam += 0.036 * Bell(crossAxis / (3.4 * veil));
                beam *= gate * _KvLight.x;

                float3 target = SafeDirection(float3(0,0,1.375 * h) - eye);
                float2 q = Sighting(dir, target);
                float r = length(q);
                float star = 0.86 * Bell(r / 0.004) + 0.28 * Bell(r / 0.014) + 0.076 * Bell(r / 0.038);
                star += 0.65 * Bell(q.x / 0.056) * Bell(q.y / 0.00093);
                star += 0.42 * Bell(q.x / 0.00078) * Bell(q.y / 0.038);
                star *= gate * smoothstep(0.14, 0.4, lengthXY) * _KvLight.y;

                float3 seam = float3(0,0,-6.25) - eye;
                float3 front = SafeDirection(seam);
                float2 uv = Sighting(dir, front);
                float glint = 0.23 * Bell(uv.y / 0.035) * Bell(uv.x / 0.226);
                glint += Bell(uv.y / 0.0063) * Bell(uv.x / 0.306);
                glint *= smoothstep(0.7, 0.936, dot(dir, front)) * smoothstep(0.42, 0.79, front.z);
                glint *= (1.0 - smoothstep(42.0, 94.0, length(seam))) * _KvLight.z;
                return _KvInk.rgb * beam + _KvFlare.rgb * (star + glint);
            }

            float4 Frag(Varying i) : SV_Target
            {
                float3 eye = CitySpace(_WorldSpaceCameraPos.xyz - _KvTip.xyz) * _KvTip.w;
                float3 dir = normalize(CitySpace(i.ray));
                float pixelAngle = max(length(ddx(dir)), length(ddy(dir)));
                if (dir.z <= 0.0) return 0;
                float3 ink = _KvInk.rgb * Field(eye, dir, pixelAngle);
                ink += TowerLight(eye, dir, pixelAngle);
                ink = saturate(ink * _KvBrush.y);
                #if defined(UNITY_COLORSPACE_GAMMA)
                    ink = 1.0 - pow(max(0.0, 1.0 - ink), 0.45454545);
                #endif
                return float4(ink, 0.0);
            }
            ENDHLSL
        }
    }
    Fallback Off
}
