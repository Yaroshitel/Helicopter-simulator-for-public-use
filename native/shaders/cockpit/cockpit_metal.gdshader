shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

// Physically-based brushed/machined aircraft hardware shader for switches, hex nuts,
// bezels, fasteners, knobs, guards, and levers.
// Prevents small metallic switches from crushing to pitch-black inside shadowed cockpits
// by combining realistic metallic PBR with subtle anisotropic grain, chamfer Fresnel glint,
// and soft cockpit sky-bounce fill.

uniform vec4 albedo_color : source_color = vec4(0.84, 0.86, 0.89, 1.0);
uniform float roughness_val = 0.28;
uniform float metallic_val = 0.72;
uniform float brush_scale = 38.0;
uniform float brush_strength = 0.14;
uniform float knurl_scale = 0.0;       // > 0 adds tactile diamond knurling on rotary knobs & grips
uniform float rim_glint = 0.28;        // Fresnel chamfer highlight so tiny switches read clearly
uniform float bounce_lift = 0.08;      // Subtle cockpit skylight bounce so metal never crushes black
uniform vec3 emission_col : source_color = vec3(0.0, 0.0, 0.0);
uniform float emission_energy = 0.0;

varying vec3 v_local;
varying vec3 v_nrm;

void vertex() {
	v_local = VERTEX;
	v_nrm = NORMAL;
}

void fragment() {
	// Procedural fine brushed metal streaks + optional diamond knurling in object space
	float b_line = sin((v_local.x * 190.0 + v_local.z * 140.0) * brush_scale * 0.04) * 0.5 + 0.5;
	float b_fine = fract(sin(dot(floor(v_local.xy * 420.0), vec2(12.9898, 78.233))) * 43758.5453);
	float grain = mix(b_line, b_fine, 0.35) - 0.5;

	float knurl = 0.0;
	if (knurl_scale > 0.01) {
		float k1 = sin((v_local.x + v_local.y) * knurl_scale * 120.0);
		float k2 = sin((v_local.x - v_local.y) * knurl_scale * 120.0);
		float k3 = sin((v_local.z + v_local.x) * knurl_scale * 120.0);
		knurl = (k1 * k2 + k3 * 0.5) * 0.35;
	}

	float ndv = clamp(dot(normalize(NORMAL), normalize(VIEW)), 0.0, 1.0);
	float fres = pow(1.0 - ndv, 2.6);
	// Top-facing hemisphere catchlight (simulates bright sky through cockpit canopy!)
	float up_catch = clamp(v_nrm.y * 0.5 + 0.5, 0.0, 1.0);

	vec3 base = albedo_color.rgb * (1.0 + grain * brush_strength + knurl * 0.16);
	// Crisp specular edge definition so small bezels, hex nuts & switch bats stand out cleanly
	vec3 rim = mix(base, vec3(0.95, 0.97, 1.0), 0.55) * fres * rim_glint * (0.45 + 0.55 * up_catch);

	ALBEDO = clamp(base, vec3(0.02), vec3(1.0));
	ROUGHNESS = clamp(roughness_val + grain * 0.10 - knurl * 0.08 - fres * 0.06, 0.06, 0.92);
	METALLIC = metallic_val;
	SPECULAR = 0.85;
	EMISSION = emission_col * emission_energy + rim + base * bounce_lift * (0.35 + 0.65 * up_catch);
}
