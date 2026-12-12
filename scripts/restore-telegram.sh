#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
query() {
  docker compose exec -T n8n-db sh -c 'psql -XAt -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
}
id=$(query <<'SQL'
SELECT id FROM workflow_entity WHERE NOT "isArchived" AND name IN ('TextMail_Buisness','TextMail');
SQL
)
case "$id" in
  ''|*[!a-zA-Z0-9_-]*) echo 'Нужен ровно один импортированный TextMail_Buisness или TextMail.' >&2; exit 1;;
esac
header=$(query <<'SQL'
SELECT id FROM credentials_entity WHERE type='httpHeaderAuth' AND name='TextMail Telegram Webhook';
SQL
)
case "$header" in *[!a-zA-Z0-9_-]*) echo 'Несколько одноимённых Header Auth. Выберите нужный в редакторе.' >&2; exit 1;; esac

docker compose exec -T n8n node - "$id" "$header" <<'JS'
const fs = require('node:fs');
const {execFileSync} = require('node:child_process');
const [id, existing] = process.argv.slice(2);
const dir = fs.mkdtempSync('/tmp/textmail-');
const cli = (...args) => execFileSync('n8n', args, {stdio: ['ignore', 'inherit', 'inherit']});
const ensure = (ok, message) => {if (!ok) throw Error(message)};
try {
  const file = `${dir}/workflow.json`;
  cli('export:workflow', `--id=${id}`, `--output=${file}`);
  const [w] = JSON.parse(fs.readFileSync(file));
  const hook = w.nodes.find(n => n.name === 'Telegram Webhook' && n.type === 'n8n-nodes-base.webhook');
  ensure(hook?.parameters.path === 'textmail', 'Проверьте маршрут Telegram Webhook');
  if (w.active) {
    console.log('Сценарий уже опубликован. Изменения не вносились.');
    process.exitCode = 0;
  } else {
    for (const name of ['LLM', 'Load Style', 'Postgres Chat Memory']) {
      const node = w.nodes.find(n => n.name === name);
      ensure(Object.values(node?.credentials || {}).some(c => c.id), `Сначала настройте ${name} в редакторе`);
    }
    const value = process.env.TG_WEBHOOK_SECRET;
    ensure(/^[a-zA-Z0-9_-]{1,256}$/.test(value || ''), 'Проверьте TG_WEBHOOK_SECRET');
    const name = 'TextMail Telegram Webhook';
    const headerId = existing || require('node:crypto').randomUUID().replaceAll('-', '').slice(0,16);
    if (!existing) {
      const path = `${dir}/header.json`;
      const data = {name:'X-Telegram-Bot-Api-Secret-Token', value};
      fs.writeFileSync(path, JSON.stringify([{id:headerId,name,type:'httpHeaderAuth',data}]), {mode:0o600});
      cli('import:credentials', `--input=${path}`);
      fs.unlinkSync(path);
    }
    Object.assign(hook.parameters, {httpMethod:'POST', authentication:'headerAuth'});
    hook.credentials = {httpHeaderAuth:{id:headerId, name}};
    w.versionId = require('node:crypto').randomUUID();
    fs.writeFileSync(file, JSON.stringify([w]));
    cli('import:workflow', `--input=${file}`);
    cli('publish:workflow', `--id=${id}`);
  }
} finally {fs.rmSync(dir, {recursive:true, force:true})}
JS
