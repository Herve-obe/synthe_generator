"""Faux positifs de vulture (détection de code mort), un par ligne, avec la raison.

Ces noms ne sont jamais appelés par notre code : c'est un cadre extérieur qui les appelle.
"""
# Qt : méthodes virtuelles appelées par la boucle d'événements
_.paintEvent
_.mousePressEvent
_.mouseMoveEvent
_.mouseReleaseEvent
_.mouseDoubleClickEvent
_.dragMoveEvent
_.dropEvent
_.dragLeaveEvent
_.closeEvent
_.sizeHint
_.paint
# http.server / socketserver : méthodes et réglages lus par le serveur HTTP
_.do_GET
_.do_POST
_.log_message
_.handle_error
_.daemon_threads
# PyAV : réglage du décodage multi-cœur, lu par le décodeur
_.thread_type
# Points d'accès lus par les tests (carte DeckLink simulée, journal, menu de verrouillage)
_.keyer_on
_.closed
_.set_logs_dir
_.lock_action
