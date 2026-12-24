shader_type spatial;
// Alpha-cutout botanical foliage cards for broad-leaved & conifer near-LOD trees.
render_mode cull_disabled;

uniform sampler2D albedo_tex : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D noise_t : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D noise_n : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform float clump = 0.9;
uniform float sway = 1.0;
uniform float sway_h = 3.0;
uniform float needle = 0.0;

varying vec3 wp;
varying vec3 wn;

void vertex() {
	vec3 org = MODEL_MATRIX[3].xyz;
	float ph = dot(org.xz, vec2(0.13, 0.17));
	float k = max(VERTEX.y - sway_h, 0.0) * 0.1;
	k *= k;
	VERTEX.x += sin(TIME * 1.15 + ph) * 0.08 * k * sway;
	VERTEX.z += cos(TIME * 0.95 + ph * 1.3) * 0.07 * k * sway;
	wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	wn = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	vec4 tex = texture(albedo_tex, UV);
	ALPHA = tex.a;
	ALPHA_SCISSOR_THRESHOLD = 0.42;

	float sc = mix(clump, clump * 0.45, needle);
	vec2 uv1 = (wp.xz + vec2(wp.y * 0.45, -wp.y * 0.35)) / sc;
	float n = texture(noise_t, uv1 * 0.35).r;
	// Neutral/warm MultiMesh instance tinting (0.85..1.10) without squaring COLOR
	vec3 c = tex.rgb * COLOR.rgb;
	c *= 0.84 + 0.32 * n;
	float up = wn.y * 0.5 + 0.5;
	c *= mix(0.68, 1.08, up);
	ALBEDO = c;

	float dist = length(wp - CAMERA_POSITION_WORLD);
	if (dist < 180.0) {
		vec3 tn = texture(normal_tex, UV).rgb * 2.0 - 1.0;
		vec3 nw = normalize(wn + vec3(tn.x, tn.y * 0.3, tn.y) * 0.45);
		NORMAL = normalize((VIEW_MATRIX * vec4(nw, 0.0)).xyz);
	}
	ROUGHNESS = 0.82;
	SPECULAR = 0.22;
	BACKLIGHT = c * 0.40;
	AO = mix(0.55, 1.0, 0.45 + 0.55 * up);
	AO_LIGHT_AFFECT = 0.35;
}
