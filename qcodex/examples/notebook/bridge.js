async ({content, index, owner}) => {
  const {connectNotebookProgram} = await import('/program.mjs');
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
  const life = new AbortController();
  let api, expected;
  connectNotebookProgram({signal:life.signal, connectProgram(program) { api=program; }},
    {app, widget, frame, current, path:()=>path});
  const check = () => { if (!current()) throw Error('Notebook changed.'); };
  check.refresh = async () => check();
  const idle = () => {
    if (widget.sessionContext.session.kernel.status !== 'idle')
      throw Error('Python is busy. Check output first.');
  };
  async function select(position) {
    const at = position - 1;
    const cell = book.widgets[at];
    if (!cell || cell.model.type !== 'code')
      throw Error('Choose a code cell from list_cells. Positions start at 1.');
    book.deselectAll();
    book.activeCellIndex = at;
    await book.scrollToItem(at);
    check();
    if (book.activeCell !== cell || book.widgets[at] !== cell)
      throw Error('Notebook changed. List cells and read again.');
  }
  window.operate = async ([name, args]) => {
    check();
    if (name === 'list_cells') {
      return {selected:book.activeCellIndex+1, cells:book.widgets.map(({model},i) =>
        ({position:i+1,type:model.type,preview:model.sharedModel.getSource().slice(0,120)}))};
    }
    if (name === 'read_cell') {
      expected = null;
      if (args.position !== undefined) {
        idle();
        await select(args.position);
      }
      args = {};
      expected = api.stamp();
    }
    if (!expected || expected !== api.stamp()) throw Error('Select one editable Python cell and read_cell again.');
    if (name === 'write_cell') {
      if (args.position !== book.activeCellIndex + 1) {
        throw Error('Wrong target. Call read_cell with position '+args.position+' immediately before write_cell at the same position.');
      }
      args = {source:args.source};
    }
    if (name === 'run_all') {
      idle();
      const kernel = widget.sessionContext.session.kernel;
      const snapshot = () => JSON.stringify(book.widgets.map(({model}) =>
        [model.id, model.type, model.sharedModel.getSource()]));
      const before = snapshot();
      const results = [];
      let remaining = 6000;
      const unchanged = () => {
        check();
        if (widget.sessionContext.session.kernel !== kernel || snapshot() !== before)
          throw Error('Notebook changed during run. Inspect the current cells before retrying.');
      };
      await kernel.restart();
      await waitForPython(widget, {valid: current});
      unchanged();
      if (api.stamp() !== expected) throw Error('Selection changed during restart. Read again.');
      for (const {model} of book.widgets) {
        if (model.type === 'code') model.clearExecution();
      }
      for (const [i, cell] of book.widgets.entries()) {
        if (cell.model.type !== 'code' || !cell.model.sharedModel.getSource().trim()) continue;
        unchanged();
        await window.operate(['read_cell', {position:i+1}]);
        unchanged();
        const run = await window.operate(['run_cell', {}]);
        unchanged();
        if (run.status === 'running') {
          return {status:'running', cell:i+1, results, next:'Poll read_output. Remaining cells have not run.'};
        }
        const output = await window.operate(['read_output', {}]);
        const text = output.text.slice(0,remaining);
        remaining -= text.length;
        results.push({...run, text, truncated:output.truncated || text.length !== output.text.length});
        if (run.status !== 'completed') return {status:'error',cell:i+1,results};
      }
      return {status:'completed',results};
    }
    if (name === 'insert_cell') {
      idle();
      if (args.position > book.widgets.length+1)
        throw Error('Insert at 1 through cell count + 1.');
      expected = null;
      const id = crypto.randomUUID();
      book.model.sharedModel.insertCell(args.position-1, {
        id,cell_type:'code',source:args.source,metadata:{},outputs:[],execution_count:null
      });
      await select(args.position);
      if (book.activeCell.model.id !== id || book.activeCell.model.sharedModel.getSource() !== args.source)
        throw Error('Insertion changed. Check list_cells before retrying.');
      expected = api.stamp();
      if (!expected) throw Error('Cell inserted. Read the new cell before running.');
      return {cell:args.position,status:'inserted',count:book.widgets.length};
    }
    if (name === 'save_copy') {
      if (widget.sessionContext.session.kernel.status !== 'idle') throw Error('Python is busy. Check output first.');
      return widget.context.model.toJSON();
    }
    const id = {read_cell:'notebook-read', write_cell:'notebook-write',
                run_cell:'notebook-run', read_output:'notebook-output'}[name];
    api.review(id,args,expected);
    const result = await api.execute(id,args,expected,check);
    // Run and write each consume one snapshot. Never accept additional edits
    // made during execution as part of the agent's own operation.
    if (name === 'write_cell' || name === 'run_cell') {
      const [token, seq] = expected.split(':');
      expected = token + ':' + (Number(seq)+1);
    }
    return result;
  };
}
