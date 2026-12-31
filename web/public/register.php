<?php
/**
 * Fishing Game - Registration Page
 * Reached from the HUD's pair link (pair.php) as ?uuid=X&code=Y. The live
 * pairing code proves the avatar; without one there is nothing to sign up.
 */
$uuid = $_GET['uuid'] ?? '';
$code = $_GET['code'] ?? '';
$name = $_GET['name'] ?? '';
?>
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Make an account - OSFishing</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;600;700&family=Fredoka:wght@600&display=swap" rel="stylesheet">
<style>
*,*::before,*::after{box-sizing:border-box;margin:0;padding:0}
body{font-family:'DM Sans',system-ui,sans-serif;font-size:17px;line-height:1.5;background:#E4F1FC;color:#082A66;min-height:100vh;display:flex;align-items:center;justify-content:center;padding:20px}
.card{background:#fff;border-radius:20px;padding:36px;max-width:460px;width:100%}
h1{font-family:Fredoka,'Trebuchet MS',sans-serif;font-weight:600;font-size:32px;line-height:1.1;margin-bottom:8px}
.info{color:#3D5A85;margin-bottom:22px}
label{display:block;font-weight:600;margin-bottom:6px}
.hint{font-weight:400;color:#54709A}
.input{width:100%;padding:12px 16px;border-radius:12px;border:1px solid #BAD5EE;background:#EAF4FD;color:#082A66;font:inherit;margin-bottom:16px}
:focus-visible{outline:3px solid #FFB547;outline-offset:2px}
.btn{width:100%;min-height:48px;border:0;border-radius:24px;background:#FFB547;color:#082A66;font-family:Fredoka,'Trebuchet MS',sans-serif;font-size:18px;font-weight:600;cursor:pointer;margin-top:6px}
.btn:disabled{opacity:.55;cursor:not-allowed}
.msg{margin-top:14px;display:none}
.msg.error{color:#C0322F;display:block}
.msg.success{color:#18713F;display:block}
.bottom-link{margin-top:18px}
a{color:#1A63CE}
</style>
</head>
<body>
<div class="card">
  <h1>Make your account</h1>

  <?php if ($uuid && $code): ?>
  <div class="info">
    Choose a name and password just for OSFishing. Don't reuse your grid password. Your HUD connects by itself.
  </div>
  <?php else: ?>
  <div class="info">
    Accounts are made from your HUD. Wear the OSFishing HUD in-world and open the link it gives you.
  </div>
  <?php endif; ?>

  <input type="hidden" id="uuid" value="<?= htmlspecialchars($uuid, ENT_QUOTES) ?>">
  <input type="hidden" id="code" value="<?= htmlspecialchars($code, ENT_QUOTES) ?>">
  <input type="hidden" id="display_name" value="<?= htmlspecialchars($name, ENT_QUOTES) ?>">

  <label for="username">Username <span class="hint">letters, numbers and _</span></label>
  <input type="text" class="input" id="username" maxlength="64">

  <label for="password">Password <span class="hint">6 characters or more</span></label>
  <input type="password" class="input" id="password">

  <label for="password2">Password again</label>
  <input type="password" class="input" id="password2">

  <button class="btn" id="submit" onclick="doRegister()">Make account</button>
  <div id="msg" class="msg" role="alert"></div>

  <div class="bottom-link">Already have an account? <a href="/?page=login">Log in</a></div>
</div>

<script>
async function doRegister() {
  const uuid = document.getElementById('uuid').value.trim();
  const code = document.getElementById('code').value.trim();
  const username = document.getElementById('username').value.trim();
  const password = document.getElementById('password').value;
  const password2 = document.getElementById('password2').value;
  const displayName = document.getElementById('display_name').value.trim();
  const msg = document.getElementById('msg');
  const btn = document.getElementById('submit');

  msg.className = 'msg';

  if (!uuid || !code) { msg.className = 'msg error'; msg.textContent = 'Open the sign-up link your HUD gives you.'; return; }
  if (username.length < 3) { msg.className = 'msg error'; msg.textContent = 'Username must be at least 3 characters.'; return; }
  if (!/^[a-zA-Z0-9_]+$/.test(username)) { msg.className = 'msg error'; msg.textContent = 'Username can only contain letters, numbers, and underscores.'; return; }
  if (password.length < 6) { msg.className = 'msg error'; msg.textContent = 'Password must be at least 6 characters.'; return; }
  if (password !== password2) { msg.className = 'msg error'; msg.textContent = 'Passwords do not match.'; return; }

  btn.disabled = true;
  btn.textContent = 'Creating...';

  try {
    const body = new URLSearchParams({ action: 'web_register', uuid, code, username, password, display_name: displayName });
    const res = await fetch('/api/', { method: 'POST', body, credentials: 'include' });
    const data = await res.json();

    if (data.success) {
      msg.className = 'msg success';
      msg.textContent = 'Done. Your HUD is connected. Now log in.';
      setTimeout(() => { window.location.href = '/?page=login'; }, 1500);
    } else {
      msg.className = 'msg error';
      msg.textContent = data.error || 'Registration failed.';
      btn.disabled = false;
      btn.textContent = 'Make account';
    }
  } catch (e) {
    msg.className = 'msg error';
    msg.textContent = 'Connection error. Please try again.';
    btn.disabled = false;
    btn.textContent = 'Make account';
  }
}

document.querySelectorAll('.input').forEach(el => {
  el.addEventListener('keydown', e => { if (e.key === 'Enter') doRegister(); });
});
</script>
</body>
</html>
