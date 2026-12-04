import numpy as np

HEADS = 8


def erf(x):
    s = np.sign(x)
    a = np.abs(x)
    t = 1 / (1 + 0.3275911 * a)
    y = 1 - ((((1.061405429 * t - 1.453152027) * t + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * np.exp(-a * a)
    return s * y
DEPTH = 5


def lin(P, name, x):
    w = P[name + ".weight"]
    y = (x.reshape(-1, x.shape[-1]) @ w.T).reshape(*x.shape[:-1], w.shape[0])
    b = name + ".bias"
    return y + P[b] if b in P else y


def norm(P, name, x):
    m = x.mean(-1, keepdims=True)
    v = ((x - m) ** 2).mean(-1, keepdims=True)
    return (x - m) / np.sqrt(v + 1e-5) * P[name + ".weight"] + P[name + ".bias"]


def softmax(x):
    x = x - x.max(-1, keepdims=True)
    e = np.exp(x)
    return e / e.sum(-1, keepdims=True)


def attention(P, name, x, F, temporal):
    B, N, C = x.shape
    c = C // HEADS
    qkv = lin(P, name + ".qkv", x).reshape(B, N, 3, HEADS, c).transpose(2, 0, 3, 1, 4)
    q, k, v = qkv[0], qkv[1], qkv[2]
    if temporal:
        q, k, v = (t.reshape(-1, F, HEADS, N, c).transpose(0, 2, 3, 1, 4) for t in (q, k, v))
        a = softmax(q @ k.swapaxes(-1, -2) * c ** -0.5)
        x = (a @ v).transpose(0, 3, 2, 1, 4).reshape(B, N, C)
    else:
        a = softmax(q @ k.swapaxes(-1, -2) * c ** -0.5)
        x = (a @ v).transpose(0, 2, 1, 3).reshape(B, N, C)
    return lin(P, name + ".proj", x)


def mlp(P, name, x):
    h = lin(P, name + ".fc1", x)
    return lin(P, name + ".fc2", 0.5 * h * (1 + erf(h * 0.7071067811865476)))


def block(P, name, x, F, order):
    for part in order:
        t = part == "t"
        x = x + attention(P, f"{name}.attn_{part}", norm(P, f"{name}.norm1_{part}", x), F, t)
        x = x + mlp(P, f"{name}.mlp_{part}", norm(P, f"{name}.norm2_{part}", x))
    return x


def forward(P, kp):
    """MotionBERT (DSTformer, lite) forward pass: kp (B, F, 17, 3) -> (B, F, 17, 3)."""
    B, F, J, _ = kp.shape
    x = lin(P, "joints_embed", kp.reshape(-1, J, 3)) + P["pos_embed"]
    C = x.shape[-1]
    x = (x.reshape(B, F, J, C) + P["temp_embed"][:, :F]).reshape(B * F, J, C)
    for i in range(DEPTH):
        st = block(P, f"blocks_st.{i}", x, F, "st")
        ts = block(P, f"blocks_ts.{i}", x, F, "ts")
        a = softmax(lin(P, f"ts_attn.{i}", np.concatenate([st, ts], -1)))
        x = st * a[..., :1] + ts * a[..., 1:]
    x = norm(P, "norm", x).reshape(B, F, J, C)
    x = np.tanh(lin(P, "pre_logits.fc", x))
    return lin(P, "head", x)
