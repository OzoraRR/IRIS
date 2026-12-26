#version 440
layout(location=0) in vec2 qt_TexCoord0;
layout(location=0) out vec4 fragColor;
layout(std140,binding=0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float closed;
};
void main() {
    // The upper lid covers most of the distance; corners close first.
    vec2 p = (qt_TexCoord0-.5) * vec2(704.,440.);
    float arch = min(1.,p.x*p.x / 70000.);
    float top = mix(-239.+87.*arch, 103.-49.*arch,closed);
    float bottom = mix(225.-56.*arch, 55.-49.*arch,closed);
    float upper = smoothstep(top-12.,top+20.,p.y);
    float lower = 1.-smoothstep(bottom-19.,bottom+8.,p.y);
    float shade = (1.-upper*lower*(1.-.28*closed))*smoothstep(0.,.20,closed);
    fragColor = vec4(0.,0.,0.,shade*qt_Opacity);
}
