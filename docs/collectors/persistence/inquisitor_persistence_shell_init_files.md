# inquisitor_persistence_shell_init_files

| | |
|---|---|
| Collecteur | [`persistence`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune règle dédiée |
| Option | `shell_init_paths` et `max_hash_bytes` dans `[persistence]` |

## Ce qu'elle mesure

Le nombre de fichiers d'initialisation de shell suivis, chacun haché et suivi
sous la forme `chemin:empreinte`. La liste par défaut de `shell_init_paths`
couvre `/etc/profile`, `/etc/profile.d/*`, `/etc/bash.bashrc`, `/etc/zsh/*`,
les fichiers de `/root` et ceux de `/home/*`. C'est un inventaire : éditer un
`.bashrc` ne change pas ce total mais fait monter `shell_init_changed`. Une
hausse signale un fichier nouveau, par exemple un script déposé dans
`/etc/profile.d`.

## Alerte associée

Aucune règle ne cible cette série, et elle ne porte pas le drapeau
d'anomalie : elle est purement contextuelle. Le constat est porté par
[`inquisitor_persistence_shell_init_changed`](inquisitor_persistence_shell_init_changed.md).

## Trouver la source

```bash
ls -l /etc/profile /etc/bash.bashrc /etc/profile.d/ /etc/zsh/
ls -l /root/.bashrc /root/.bash_profile /root/.profile /root/.zshrc
python3 -m json.tool /var/lib/inquisitor/baseline/persistence.json
```

Les deux `ls` reproduisent l'expansion de `shell_init_paths` pour la partie
système et pour `/root` ; ajoutez `/home/*` si des comptes y existent. La
baseline, clé `shell_init`, liste les entrées `chemin:empreinte` de
référence.

## Faux positif

Aucun faux positif connu : la série n'expose qu'un inventaire brut.
