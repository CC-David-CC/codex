async ({content, index, owner}) => {
  const {notebookCells} = await import('/cell-mcp.mjs');
  const {waitForNotebookApp, waitForPythonSpec, waitForPython} = await import('/kernel-start.mjs');
  const frame = document.querySelector('iframe');
  const valid = () => frame.isConnected;
  frame.src = '/node_modules/jupyterlite/lab/index.html?codi_owner=' + owner;
  const app = await waitForNotebookApp(() => frame.contentWindow?.jupyterapp, {valid});
  await app.serviceManager.ready;
  await waitForPythonSpec(() => app.serviceManager.kernelspecs.specs, {valid});
  const path = 'session.ipynb';
  await app.serviceManager.contents.save(path, {type:'notebook', format:'json', content});
  const widget = await app.commands.execute('docmanager:open',
    {path, kernelPreference:{name:'python', autoStartDefault:true}});
  await widget.context.ready;
  await waitForPython(widget, {valid});
  const book = widget.content;
  book.activeCellIndex = index;
  await book.scrollToItem(index);
  const current = () => app.shell.currentWidget === widget && widget.context.path === path;
  // Use the same cell registry as browser QCodex. Only the agent's selection
  // changes on reads. Never drive the Jupyter cursor to target an edit.
  const context = widget.sessionContext;
  const api = notebookCells(book, context);
  const check = () => {
    if (!current()) throw Error('Notebook changed. Return to the original notebook.');
  };
  let snapshot, selected = index + 1, edit;
  const pending = new Set();
  const refresh = () => { snapshot = api.list(); };
  const target = position => {
    const cell = snapshot?.cells[position - 1];
    if (!cell) throw Error('No such position. List cells and read the target.');
    return {id:cell.id, revision:snapshot.revision};
  };
  const result = ({id,revision,...rest},position) =>
    ({...rest, position, cell:position});
  // Jupyter reports long cells as pending. Await the original execution
  // on the next read, never call execute a second time to obtain a result.
  const running = new Map();
  async function settle(key) {
    const done = running.get(key.id);
    if (!done) return;
    let timer;
    try {
      const reply = await Promise.race([done,
        new Promise(resolve => { timer = setTimeout(() => resolve(null), 15000); })]);
      check();
      if (api.list().revision !== key.revision)
        throw Error('Notebook changed while running. List cells again.');
      if (!reply) return 'running';
      running.delete(key.id);
      return reply.content?.status === 'ok' ? 'completed' : 'error';
    } finally { clearTimeout(timer); }
  }
  const run = async (key, position, batch = false) => {
    const execution = api.run(key);
    const done = book.widgets[position-1].outputArea?.future?.done?.catch(() => ({}));
    const data = await execution;
    check();
    running.delete(key.id);
    if (data.status === 'running' && done) {
      running.set(key.id,done);
      if (batch) data.status = await settle(key);
    }
    pending.delete(key.id);
    return result(data,position);
  };
  async function runAll() {
    const {revision,cells} = snapshot;
    const kernel = context.session.kernel;
    const unchanged = () => {
      check();
      if (context.session.kernel !== kernel || api.list().revision !== revision)
        throw Error('Notebook changed during run. Inspect the current cells before retrying.');
    };
    const code = cells.filter(c => c.type === 'code' &&
      book.widgets[c.position-1].model.sharedModel.getSource().trim());
    if (!code.length) throw Error('Add Python code first.');
    running.clear();
    await kernel.restart();
    await waitForPython(widget, {valid: current});
    unchanged();
    api.verify(revision);
    for (const {model} of book.widgets) {
      if (model.type === 'code') {
        model.clearExecution();
        pending.add(model.id);
      }
    }
    const results = [];
    let remaining = 6000;
    for (const {id, position} of code) {
      unchanged();
      selected = position;
      const key = {id, revision};
      const status = await run(key,position,true);
      unchanged();
      if (status.status === 'running') {
        return {status:'running', cell:position, results,
          next:'Poll read_output at this position. Remaining cells have not run.'};
      }
      const output = api.output(key);
      const text = output.text.slice(0,remaining);
      remaining -= text.length;
      results.push({...status,text,truncated:output.truncated || text.length !== output.text.length});
      if (status.status !== 'completed') return {status:'error',cell:position,results};
    }
    return {status:'completed',results};
  }
  window.operate = async ([name, args]) => {
    check();
    const permit = edit;
    edit = null;
    if (name === 'list_cells') {
      refresh();
      return {selected,cells:snapshot.cells.map(({id,...cell}) => cell)};
    }
    const position = args.position ?? selected;
    if (name === 'read_cell') {
      refresh();
      const key = target(position);
      const data = api.read(key);
      selected = position;
      if (!data.truncated && data.type !== 'raw') edit = key;
      return result(data,position);
    }
    if (!snapshot) throw Error('Call list_cells or read_cell first.');
    const {revision} = snapshot;
    if (name === 'save_copy') {
      api.verify(revision);
      return widget.context.model.toJSON();
    }
    if (name === 'run_all') {
      api.verify(revision);
      return runAll();
    }
    if (name === 'insert_cell') {
      api.verify(revision);
      const type = args.type ?? 'code';
      const data = api.insert({revision,position,type,source:args.source});
      if (type === 'code') pending.add(data.id);
      refresh();
      selected = position;
      return {...result(data,position),count:snapshot.cells.length};
    }
    const key = target(position);
    if (name === 'write_cell' || name === 'delete_cell') {
      if (permit?.id !== key.id || permit.revision !== revision)
        throw Error('Read the complete code or Markdown cell at position '+position+' immediately before editing that position.');
      api.verify(revision);
      const remove = name === 'delete_cell';
      const model = book.widgets[position-1].model;
      if (remove && model.getMetadata('deletable') === false)
        throw Error('Cell is protected against deletion.');
      const data = remove ? api.remove(key) : api.write({...key, position, source:args.source});
      running.delete(key.id);
      if (remove) pending.delete(key.id);
      else if (model.type === 'code') pending.add(key.id);
      refresh();
      selected = Math.min(position, snapshot.cells.length);
      return {...result(data,position),count:snapshot.cells.length};
    }
    if (name === 'run_cell') {
      selected = position;
      return run(key,position);
    }
    if (await settle(key) === 'running')
      throw Error('Python is still running. Poll read_output without resubmitting.');
    if (pending.has(key.id)) throw Error('Run this cell before reading output.');
    if (name === 'read_output') return result(api.output(key),position);
    if (name === 'read_plot') return api.image({...key,index:args.index});
    throw Error('Unknown notebook operation.');
  };
}
