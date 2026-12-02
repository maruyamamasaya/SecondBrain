/* 背景を押して離した場合だけ閉じる。内容から背景へのドラッグでは閉じない。 */
'use strict';
(() => {
  for (const dialog of document.querySelectorAll('dialog')) {
    let startedOutside = false;
    const outside = event => {
      if (event.target !== dialog) return false;
      const rect = dialog.getBoundingClientRect();
      return event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom;
    };
    dialog.addEventListener('pointerdown', event => { startedOutside = event.button === 0 && outside(event); });
    dialog.addEventListener('pointercancel', () => { startedOutside = false; });
    dialog.addEventListener('close', () => { startedOutside = false; });
    dialog.addEventListener('click', event => {
      const dismiss = startedOutside && outside(event);
      startedOutside = false;
      if (!dialog.open || !dismiss) return;
      if (dialog.id === 'persona-dialog') closePersona();
      else if (dialog.id === 'user-profile-dialog') window.SecondBrainUserProfiles.close();
      else if (dialog.id === 'compose-dialog' && document.getElementById('compose-close')?.disabled) return;
      else dialog.close();
    });
  }
})();
