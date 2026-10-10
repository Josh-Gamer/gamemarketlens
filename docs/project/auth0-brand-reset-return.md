# Auth0 brand, reset return and native theme

Implementation evidence dated October10, 2026 UTC. External configuration
adoption is distinct from repository delivery and real password-reset acceptance.
This does not complete the existing A–D Goal.

## Authority and scope

Fresh native fetch/FETCH_HEAD/HEAD/main/origin/main/direct remote and the GitHub
connector agreed on `2e3ffee98972187667257b869deb5a84fdfaace8`.
The clean active worktree created `codex/auth0-brand-reset-return`.
The author separately approved12 brand/copy/return fields, then the10-field
native-theme preview and publication. Existing accounts, application identifiers,
connections, permissions, OTP expiry, resend limits and password rules are outside
the writes. No database operation, model/source call or paid-plan change applies.

The target is the existing regular-web GameMarketLens application in the
existing Auth0 tenant. Internal test and password-observation applications retain
their names. The application display name is presentation, not a client-ID change.

## Twelve-field configuration receipt and recovery

All12 fields were saved and independently loaded back by03:53:47Z.
The exact replacement/rollback values are:

| Field | Before | Adopted |
| --- | --- | --- |
| Application name | gmi-portfolio | GameMarketLens |
| Application Login URI | empty | https://gamemarketlens.com/login |
| Tenant Friendly Name | empty | GameMarketLens |
| Tenant Login URI | empty | https://gamemarketlens.com/login |
| zh-CN email-identifier-challenge.resendText | 没接到电话？ | 没有收到邮件？ |
| zh-CN email-identifier-challenge.resendActionText | 请重拨 | 重新发送验证码 |
| zh-TW email-identifier-challenge.resendText | 沒接到電話嗎？ | 沒有收到郵件？ |
| zh-TW email-identifier-challenge.resendActionText | 再次通話 | 重新傳送驗證碼 |
| en reset-password-success.buttonText | Back to ${clientName} | Return to sign in |
| zh-CN reset-password-success.buttonText | 返回 ${clientName} | 返回登录 |
| zh-TW reset-password-success.buttonText | 返回 ${clientName} | 返回登入 |
| zh-TW reset-password-request.pageTitle | tg | 重設您的密碼 &#124; ${clientName} |

Correct English email-code copy remains "Didn't receive a code?" and "Resend".
No email/code delivery was initiated by the agent. Success descriptions continue
to state that the password changed; they do not assert an authenticated session.

The supported [Auth0 default-login-route mechanism](https://auth0.com/docs/authenticate/login/auth0-universal-login/configure-default-login-routes)
uses the application URI first and tenant URI as a fallback when no application
entry is available. Both point to the website's normal HTTPS login route, never
its OAuth callback. Existing route inspection and browser preparation confirmed
that /login, including an issuer parameter, does not itself enter a redirect
loop; the user retains the explicit sign-in action. A current authenticated
/login observation showed the account state without a new authorization request.
A successful reset still requires normal login and existing session checks.

Rollback is limited to the exact fields above and their recorded old values;
do not reset all prompt translations or restore a whole tenant snapshot.
The dashboard did not expose whether each former default was an absent override
or an explicit custom value. Restoring displayed old values is not an original
override-export claim.

## Ten-field native-theme adoption

The author requested closer visual alignment with the product. Source and
hosted computed style showed5.6px button/input corners, deep teal #086a71,
warm paper #f8f8f3 and dark blue #152534. The native editor was sufficient;
no custom login template, script or additional font dependency was introduced.

| Native field | Before | Adopted |
| --- | --- | --- |
| Button border radius | 3px | 6px |
| Input border radius | 3px | 6px |
| Widget corner radius | 5px | 12px |
| Base Focus Color | #635dff | #1b8997 |
| Links & focused components | #635dff | #086a71 |
| Header | #1e212a | #152534 |
| Body | #1e212a | #152534 |
| Input filled text | #000000 | #152534 |
| Input labels & placeholders | #65676e | #526571 |
| Input border | #c9cace | #81949e |

The existing teal primary/white label, warm background, transparent G logo,
font settings, widget shadow, border weights and other colors were preserved.
The input border stays in the product's blue-gray family with computed white
background contrast3.15:1; copying #90a0a8 exactly would yield2.70:1.
Primary/white contrast is6.34:1, focus/white4.14:1, label/white6.07:1 and
dark-text/white15.60:1. These are color-pair calculations, not blanket WCAG
certification or proof of every interactive state.

A real native-editor preview was inspected before separate approval.
Save and publish was requested03:57:50Z; the editor reported all changes live
at03:58:05Z. A fresh page reload independently confirmed all10 values by03:58:31Z.
Recovery is restricted to the recorded ten old values and independent readback.
No whole-theme reset or security setting change is authorized by this receipt.

## Verification and limits

Independent configuration readback passed12/12 plus10/10 fields.
English/Simplified/Traditional native previews were reviewed for forgot-password,
new-password and success copy (nine reset screens); the three email-code copy
sets were separately checked. Native preview placeholders such as My App and
example social/MFA controls are dashboard samples, not enabled product features.
The theme-editor zoom controls magnify the canvas only; they are not browser
100%/200% evidence.

The author personally completed an English reset in an independent Chrome
window. The actual hosted success page showed "Password Changed!", the correct
success description, GameMarketLens in the page title and "Return to sign in".
The link targets the normal /login route with Auth0's issuer parameter.
Keyboard activation reached GameMarketLens /login, explicitly signed out with
a deliberate Sign in button; no immediate redirect loop or automatic-login
claim occurred. A subsequent normal Sign in opened the branded hosted
identifier page. Password entry after that return was not exercised.

Actual English success-page computed styles confirmed6px button/12px card
corners, adopted dark text/teal button and24 CSSpx between description and button.
The author questioned that gap. It is retained: the native editor exposes no
independent control for this gap, and the surrounding large card whitespace
explains the visual contrast. No custom template or extra configuration was
introduced. Keyboard focus is visible;320/390/640 CSSpx measurements show no
horizontal overflow or button clipping, with the320px screenshot visually
reviewed. Temporary viewport overrides were cleared. That English observation
did not independently establish browser100%/200%; later user-confirmed Simplified
zoom evidence is recorded below. Native color/corner changes do not alter global
typography, scaling or breakpoints, and reflow is not zoom evidence.

Actual hosted identifier pages also showed the three localized GameMarketLens
titles/headings,6px input corners and adopted text colors. Traditional identifier
reflow passed320/390/640 CSSpx. An initial generic button locator selected an
auxiliary submit control; those button measurements are excluded. Inspection
of the main52px teal Continue button confirmed its6px radius.

The author next completed the Simplified reset. Its actual success page read
已更改密码！ / 您的密码已成功更改。 / 返回登录, with the correct branded title.
The author explicitly confirmed Chrome100% and then200% on that same page.
Agent in-page checks confirmed the24px gap,6px button, no horizontal overflow,
visible focus and keyboard access to the below-fold button at200%. Activating it
returned to signed-out /login with no immediate loop. Requested320/390/640
viewport overrides in that later200% state all still measured768 CSSpx:
those three narrow checks are **NOT VERIFIED**, not passed or represented as
real zoom. The prior actual English320/390/640 results remain separately scoped.

The author completed the Traditional reset and explicitly confirmed200%, then
100%, on the same actual success page. At04:22:36Z it showed 密碼已變更！ /
您的密碼已成功變更。 / 返回登入 and the branded success title. Both zoom states
had the24px gap,6px button, visible keyboard focus and no horizontal overflow;
the below-fold200% button remained reachable. A tab-scoped CDP viewport override
then measured exactly320/390/640 CSSpx with no overflow or lost controls; the
320px JPEG was visually reviewed and overrides were cleared. This corrects the
harness targeting for that Traditional check, not the excluded Simplified widths.
Keyboard activation returned to the normal signed-out Traditional /login page
by04:24:31Z, with one explicit 登入 action and no immediate redirect loop.
No warning/error console entries were captured in this flow. The network buffer
was truncated: observed asset200 responses do not prove a complete request trace.
All three real reset/return flows now passed within these dated scopes; no
email/code was sent or password entered by the agent.

Local backend/frontend/extension suites and complete typing were not rerun:
no repository executable, dependency, build, authentication protocol or export
code changed. Existing SC24 code acceptance remains separately dated. A future
documentation CI pass cannot validate these external Auth0 settings or replace
the separately completed real browser checks. No PDF or paid three-account
generation applies.

## Retained observations and evidence

Auth0 language/prompt selection loads asynchronously and can reset Screen to
reset-password-request. A Traditional read initially saw 繼續 in that different
screen. A Simplified prewrite guard saw 继续 and prevented a write. Fresh selected
language/prompt/screen observations resolved both; no blind repeated save or
incorrect-screen edit occurred. These were UI selection races, not observed
production-save errors. One DOM observation immediately after keyboard return
navigation timed out. A subsequent read-only observation found the correct
/login destination; activation was not repeated.

Only minimal public configuration receipts and screenshots are retained locally;
no password, token, callback query or private report body is retained here.
Native JPEG captures use .jpg, verified FFD8FF signatures and visual inspection.
No JPEG is described as PNG. Preview-only captures remain distinct from the
published-state capture.

| Local evidence | SHA256 |
| --- | --- |
| Twelve-field independent readback | 5863831b528377b37a854025959c0011d6ea53a4e0f40d1e5d753f29be8a11c1 |
| Ten-field adoption/readback | d7cdc4ae3b39251ca0081dabff7218903a58c731fd90f5cfa7565135fe66d35c |
| Published theme-editor JPEG | 339579af7f156ca18bacee014ba92293d879799ae80df3b2f0587cab6b7f05c1 |
| English real-flow receipt | 0c2b0fcdcceb6b9a70fe80feabf27284065dadf6d994e530e75f964c2b3ce013 |
| Simplified real-flow receipt | 22c3bff7e171c23287c6a4f513d9e91365d7cb92032f739cba13a12bd0f52991 |
| Traditional real-flow receipt | 45d08de44b97ababbc741cd586c6fdf8fb1829db7b46a7c52b90ad1552055a12 |
| Traditional100% JPEG | 525015d204b65136be8d983a04a631e61e567822ab5a576372441b8fd4b2d1c6 |
| Traditional200% focused JPEG | 08b00c023c2fb20147b43123b096edd7cf229a04ed7fd937bf9af361301a6032 |
| Real English success JPEG | 8c46c1a66b91f7c9d9764aefe077e01b67e51721cd14d3c12fde41e703eb5776 |
| Hosted login theme readback | bf81b27f1f0231fbde31cb2d0f0253939bfd4debd798d503a0a196843f7d9731 |

External adoption and the scoped browser acceptance are complete. Repository
receipt delivery is recorded in the handoff and milestone ledger; a Markdown CI
result is not a new application deployment or runtime test pass. Current schema
stays SC24/r5ir0055, with two execution slots, USD7 service tier and all source,
fee, recovery, account and Release responsibilities retained.
