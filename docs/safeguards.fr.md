# Garde-fous

Un clic sur le bouton ne se contente pas d'effacer la couche : il exécute les
vérifications mêmes de la commande native *Supprimer la couche* de QGIS
(`QgisApp::removeLayer()` dans les sources de QGIS), dans le même ordre, avec
les mêmes fenêtres et les mêmes textes. La première vérification qui refuse
arrête tout : la couche reste dans le projet, intacte.

Les fenêtres sont celles de QGIS : elles s'affichent dans la langue de QGIS,
avec les traductions fournies par QGIS lui-même.

## Groupes

Le bouton d'un groupe applique les mêmes vérifications que QGIS lorsqu'un
groupe est sélectionné puis supprimé avec sa propre commande : chaque
vérification porte sur **toutes les couches du groupe**, sous-groupes
compris, chaque couche une seule fois (même si elle apparaît plusieurs fois
dans le groupe), dans l'ordre de l'arbre des couches.

- Une seule couche requise refuse toute la suppression ; l'avertissement
  liste toutes les couches requises du groupe.
- Chaque couche avec des modifications non enregistrées a sa propre
  question. **Annuler** sur l'une d'elles conserve tout le groupe ; comme
  dans QGIS, les réponses déjà données pour les couches précédentes restent
  acquises (leurs modifications sont enregistrées ou abandonnées).
- Une tâche en cours sur n'importe quelle couche du groupe refuse toute la
  suppression ; l'avertissement liste toutes les tâches.
- La confirmation compte les entrées supprimées, pas les couches : supprimer
  un groupe demande *Supprimer 1 entrée de légende ?*, quel que soit le
  nombre de ses couches.

## 1. Couches requises

Un projet peut protéger certaines de ses couches contre la suppression : dans
**Projet > Propriétés… > Sources de données**, cocher la colonne **Requis**
d'une couche.

Un clic sur le bouton d'une telle couche affiche l'avertissement **Couches
requises** :

> Les couches suivantes sont déclarées comme requises par le projet
>
> *nom de la couche*
>
> Merci de les désélectionner (ou de les rendre non requises) et ressayer.

La couche est conservée. Pour la supprimer malgré tout, décocher d'abord
**Requis**.

## 2. Couches en cours d'édition

Une couche en mode édition peut contenir des modifications pas encore
enregistrées. Le plugin ne supprime jamais une telle couche sans prévenir :

- **sans modification non enregistrée**, le mode édition est simplement
  quitté et la suppression continue ;
- **avec des modifications non enregistrées**, QGIS pose la question dans une
  fenêtre **Arrêter l'édition** : *Voulez-vous enregistrer les modifications
  pour la couche* … *?*, avec trois boutons :
    - **Enregistrer** écrit les modifications dans la source de données, puis
      la suppression continue ;
    - le bouton qui abandonne les modifications (son libellé dépend de la
      traduction de Qt) les annule, puis la suppression continue ;
    - **Annuler** (ou ++escape++, ou la fermeture de la fenêtre) arrête la
      suppression : la couche reste en mode édition avec toutes ses
      modifications.

Si l'enregistrement échoue (une contrainte n'est pas respectée, la base de
données refuse les modifications…), la barre de messages affiche *Impossible
de valider les changements pour la couche* …, avec les erreurs, et la couche
est conservée avec ses modifications, pour pouvoir les corriger et
réessayer. Si l'abandon échoue, la barre de messages affiche *Problèmes lors
de la restauration* et la couche est également conservée.

### Groupes de transactions

Lorsque le projet regroupe les modifications de plusieurs couches
(**Projet > Propriétés… > Sources de données > Mode de transaction**) :

- **Groupes de transactions automatiques** : les couches d'une même connexion
  à une base de données sont enregistrées ou annulées ensemble. La question
  liste toutes les couches modifiées du groupe (*Voulez-vous enregistrer les
  modifications pour les couches* … *?*), et la réponse s'applique à toutes ;
- **Groupes de transactions mises en mémoire tampon** : toutes les couches en
  édition du projet sont enregistrées ou annulées ensemble, et la question
  les liste toutes.

!!! note "Différence avec QGIS"
    En mode **Groupes de transactions automatiques**, la commande *Supprimer la
    couche* de QGIS ne regarde que le groupe de transactions de la couche : une
    couche modifiée qui n'appartient à aucun groupe (couche mémoire, shapefile,
    CSV…) est supprimée sans aucune question, et ses modifications sont
    perdues. Le plugin pose au contraire la question habituelle
    *Enregistrer / Ignorer / Annuler* pour une telle couche, afin qu'aucune
    modification ne soit jamais perdue sans demander. Dans tous les autres
    modes de transaction, le plugin et QGIS se comportent de la même façon.

### Couches maillage et nuages de points

La même question est posée pour une couche maillage en mode édition (édition
du maillage) et pour un nuage de points en mode édition (QGIS 3.42 ou plus
récent). Jusqu'à QGIS 4.2, la commande native elle-même ne vérifie que les
couches vecteur ; le plugin applique déjà le comportement de la version de
développement de QGIS, qui vérifie toutes les couches modifiables, afin que
les modifications ne soient jamais perdues, quelle que soit la version de
QGIS.

Une couche modifiable d'un autre type (fournie par une extension, par
exemple) qui a des modifications non enregistrées est refusée, avec le
message *La couche* … *contient des modifications non enregistrées.
Enregistrez-les ou abandonnez-les, puis réessayez.* : le plugin ne peut pas
enregistrer ni abandonner des modifications qu'il ne connaît pas.

## 3. Tâches en cours

Une couche lue par une tâche du gestionnaire de tâches de QGIS (un export, un
algorithme de traitement lancé en arrière-plan…) ne peut pas être supprimée
tant que la tâche s'exécute : la supprimer pourrait faire planter QGIS ou
corrompre le résultat. Un avertissement **Tâches actives** liste les tâches :

> Les tâches suivantes sont en cours d'exécution et dépendent de cette
> couche:
>
> • *description de la tâche*
>
> Annulez ces tâches et réessayez.

Attendre la fin des tâches, ou les annuler depuis le gestionnaire de tâches
(la barre de progression en bas de la fenêtre de QGIS), puis cliquer de
nouveau.

## 4. Confirmation

Enfin, QGIS demande **Supprimer couches et groupes** : *Supprimer 1 entrée
de légende ?*, avec **OK** et **Annuler**. Seul **Annuler** (ou ++escape++)
conserve la couche ou le groupe.

Lorsque le groupe contient, parmi ses enfants directs, des couches cachées
(couches déclarées privées par une extension ou un script, que le panneau
**Couches** n'affiche pas), QGIS ajoute *Les couches cachées suivantes seront
supprimées:* et leurs noms (dix au plus, puis *(N couche(s) cachées
supplémentaires)*). Comme
dans QGIS, les couches cachées de ses sous-groupes ne sont pas listées.

Cette question n'est pas posée :

- lorsque ++shift++ est maintenue enfoncée pendant le clic ;
- lorsque **Préférences > Options > Général > Fichiers projet > Demander une
  confirmation lorsqu'une couche va être ôtée** est décochée (cette option
  est commune avec la commande de QGIS) ;
- lorsque le groupe est vide.

## La suppression

Quand toutes les vérifications sont passées, le plugin retire l'entrée
cliquée (la couche ou le groupe) de l'arbre des couches, exactement comme
QGIS. Un groupe rendu comme une couche de groupe (**Rendre les couches comme
un groupe**, dans la symbologie du groupe) perd aussi cette couche de
groupe. Le projet retire ensuite les couches qui
n'ont plus aucune entrée dans l'arbre : une couche qui a encore une autre
entrée ailleurs reste dans le projet. La barre d'état affiche *1 entrée de
légende supprimée.* et la carte est rafraîchie.

Si l'entrée a été supprimée entre-temps par autre chose (une autre
extension, un script) pendant qu'une fenêtre était ouverte, le plugin ne fait
rien de plus.
