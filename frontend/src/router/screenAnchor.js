// Issue 960: vue-router takes a refused Back / Forward back by the size of the LAST step. Once a newer press has replaced a waiting
// navigation (the leave question, an edit still waiting), that step is not the distance to the page on screen. So each step is
// measured from the entry the screen shows: a refusal then returns to it however many presses came before.
export function anchorToScreen(history, router, position = () => window.history.state?.position) {
  let shown = null // the history position of the page on screen
  const listen = history.listen
  history.listen = (fn) => listen((to, from, info) => {
    const at = position()
    fn(to, from, typeof shown === 'number' && typeof at === 'number' ? { ...info, delta: at - shown } : info)
  })
  router.afterEach((_to, _from, failure) => { if (!failure) shown = position() })
  return router
}
