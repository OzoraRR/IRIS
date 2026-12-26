#version 440
layout(location=0) in vec2 qt_TexCoord0;
layout(location=0) out vec4 fragColor;
layout(std140,binding=0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    vec2 direction;
    float droop;
};
layout(binding=1) uniform sampler2D source;
layout(binding=2) uniform sampler2D veins;
const vec2 size = vec2(640.,400.);
const vec2 center = vec2(343.,206.);
const vec2 aspect = vec2(1.,1.055);
float photo(vec2 p) { return texture(source,(p+center)/size).r; }

// Fine detail from two side glances in the original video. Sample it
// in rotating globe coordinates; lighting stays in the camera frame.
float vessel(vec2 uv) {
    // Isolate fine tonal variations without copying glare or lid edges.
    vec2 scale = 1./vec2(1280.,400.);
    float mid = texture(veins,uv*scale).r;
    vec2 a = vec2(12.,5.), b = vec2(-5.,12.);
    float mean = (texture(veins,(uv+a)*scale).r + texture(veins,(uv-a)*scale).r
                + texture(veins,(uv+b)*scale).r + texture(veins,(uv-b)*scale).r)*.25;
    float delta = mid-mean;
    return clamp(delta,-.072,.033);
}
float sclera(vec2 p, vec2 local) {
    float rad = length(p/aspect);
    float base = photo(p);
    float light = .63 - .00106*p.x - .00052*p.y;
    light *= 1.-.41*smoothstep(68.,145.,abs(p.y)+.00063*p.x*p.x);
    // Use continuous patches from frames 36 and 84. Fade the boundaries
    // instead of repeating the same branching pattern in mirror image.
    vec2 right = vec2(295.,203.) + vec2(1.37,.78)*(local-vec2(100.,0.));
    vec2 left = vec2(320.,252.) + vec2(1.29,.68)*(local+vec2(100.,0.));
    float r = smoothstep(304.,330.,right.x)*(1.-smoothstep(451.,484.,right.x))
            *smoothstep(168.,188.,right.y)*(1.-smoothstep(265.,298.,right.y));
    float l = smoothstep(152.,181.,left.x)*(1.-smoothstep(300.,324.,left.x))
            *smoothstep(193.,218.,left.y)*(1.-smoothstep(301.,324.,left.y));
    float detail = vessel(left+vec2(640.,0.))*l + vessel(right)*r;
    float fixedEdge = smoothstep(108.,156.,rad);
    fixedEdge = max(fixedEdge,smoothstep(109.,127.,abs(p.y)));
    return mix(light,base,fixedEdge)+detail*1.02*smoothstep(.08,.38,mix(light,base,fixedEdge))*(1.-smoothstep(172.,216.,rad));
}

void main() {
    vec2 p = qt_TexCoord0*size-center;
    vec2 g = direction*inversesqrt(1.+.23*dot(direction,direction));
    // Orthographic intersection with a spherical globe. The rotating
    // circular iris is a cap of fixed angular radius on the globe.
    const float radius = 227.;
    const float iris = 101.;
    vec2 tilt = g*vec2(.420,.205);
    vec3 axis = vec3(tilt,sqrt(1.-dot(tilt,tilt)));
    vec2 xy = p/aspect;
    vec3 hit = vec3(xy,sqrt(max(0.,radius*radius-dot(xy,xy))));
    float cutoff = sqrt(radius*radius-iris*iris);
    float depth = dot(hit,axis)-cutoff;
    vec2 local = xy - tilt*(hit.z+dot(tilt,xy)/(1.+axis.z));
    float edgeDetail = photo(local*aspect);
    float irisMask = smoothstep(-3.65,3.65,depth+.8-edgeDetail*3.4);
    float lidY = p.y-5.*g.y+10.*droop;
    irisMask *= 1.-smoothstep(114.,140.,lidY+.00085*p.x*p.x);

    float hinge = 1.-smoothstep(72.,227.,abs(p.x));
    // Carry the lash line and shadow together, anchored at both corners.
    float upper = 1.-smoothstep(-70.,64.,p.y);
    float relax = droop * (56. + .045*p.x);
    float lift = hinge * mix(5.*g.y - 10.*droop, 23.*g.y + relax, upper);
    vec2 lid = p-vec2(0.,lift);
    float plate = sclera(lid,local);
    float shadow = smoothstep(.01,.35,plate);
    float value = plate*(1.-irisMask);
    value *= 1.-.10*exp(-abs(depth)*.12);
    // Soft shadow below the upper lashes when looking up.
    value *= 1.-.42*smoothstep(79.,147.,-lid.y+.00084*lid.x*lid.x);

    // The curved cornea moves the catchlights only a fraction of iris travel.
    vec2 reflection = p - tilt*vec2(134.,99.);
    float spark = photo(reflection)*(1.-smoothstep(77.,90.,length(reflection/aspect)));
    value = max(value,spark*shadow);
    fragColor = vec4(vec3(value),1.)*qt_Opacity;
}
