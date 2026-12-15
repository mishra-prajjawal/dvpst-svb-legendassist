const stream = new EventSource('/events/stream/');
let pending;
stream.onmessage = async () => {
  pending?.abort();
  pending = new AbortController();
  try {
    const response = await fetch(location.href, {signal:pending.signal,cache:'no-store'});
    if(response.redirected || response.status === 403){
      stream.close();
      location.assign('/login/');
      return;
    }
    if(!response.ok) throw Error();
    const page = new DOMParser().parseFromString(await response.text(),'text/html');
    // A mode change in another tab must update the banner and navigation too.
    if (Boolean(page.querySelector('.simulation')) !== Boolean(document.querySelector('.simulation'))) {
      stream.close();
      location.reload();
      return;
    }
    const main = document.querySelector('main');
    const focus = document.activeElement;
    const search = main.querySelector('[name=q]');
    const tab = main.querySelector('button[onclick*="switchTab"].border-brand-green');
    const next = page.querySelector('main');
    if(search && next.querySelector('[name=q]')) next.querySelector('[name=q]').replaceWith(search);
    main.replaceWith(next);
    if(tab) Array.from(next.querySelectorAll('button')).find(b=>b.getAttribute('onclick')===tab.getAttribute('onclick'))?.click();
    if(focus.isConnected) focus.focus({preventScroll:true});
  }catch(error){
    if(error.name!=="AbortError") setTimeout(() => stream.onmessage(),5000);
  }
};
