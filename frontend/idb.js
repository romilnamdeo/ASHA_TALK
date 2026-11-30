/* IndexedDB wrapper for ASHA Talk offline queue and draft persistence (with localStorage fallback). */
(function (root) {
  var DB_NAME = "asha_talk_db";
  var DB_VER = 1;
  var STORE_QUEUE = "pending_visits";
  var STORE_META = "meta";

  function hasIDB() {
    return typeof indexedDB !== "undefined";
  }

  function openDB() {
    return new Promise(function (resolve, reject) {
      if (!hasIDB()) { return reject(new Error("no_idb")); }
      var req = indexedDB.open(DB_NAME, DB_VER);
      req.onupgradeneeded = function (e) {
        var db = e.target.result;
        if (!db.objectStoreNames.contains(STORE_QUEUE)) {
          db.createObjectStore(STORE_QUEUE, { keyPath: "client_id" });
        }
        if (!db.objectStoreNames.contains(STORE_META)) {
          db.createObjectStore(STORE_META, { keyPath: "key" });
        }
      };
      req.onsuccess = function () { resolve(req.result); };
      req.onerror = function () { reject(req.error); };
    });
  }

  function lsGet(k, def) {
    try { return JSON.parse(localStorage.getItem(k) || "null") || def; } catch (e) { return def; }
  }
  function lsSet(k, v) {
    try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {}
  }

  var CURRENT_SCOPE = "default";

  function draftKey() { return "draft:" + CURRENT_SCOPE; }
  function lsPendingKey() { return "asha_pending_visits:" + CURRENT_SCOPE; }

  var API = {
    setScope: function (scopeKey) {
      CURRENT_SCOPE = String(scopeKey || "default");
    },

    getPending: function () {
      return openDB().then(function (db) {
        return new Promise(function (resolve, reject) {
          var tx = db.transaction(STORE_QUEUE, "readonly");
          var req = tx.objectStore(STORE_QUEUE).getAll();
          req.onsuccess = function () {
            var all = req.result || [];
            resolve(all.filter(function (x) {
              return (x.owner_key || "default") === CURRENT_SCOPE;
            }));
          };
          req.onerror = function () { reject(req.error); };
        });
      }).catch(function () {
        return lsGet(lsPendingKey(), []);
      });
    },

    addPending: function (item) {
      if (!item.client_id) {
        item.client_id = "cid-" + Date.now() + "-" + Math.random().toString(36).slice(2, 8);
      }
      item.owner_key = CURRENT_SCOPE;
      return openDB().then(function (db) {
        return new Promise(function (resolve, reject) {
          var tx = db.transaction(STORE_QUEUE, "readwrite");
          tx.objectStore(STORE_QUEUE).put(item);
          tx.oncomplete = function () { resolve(item); };
          tx.onerror = function () { reject(tx.error); };
        });
      }).catch(function () {
        var list = lsGet(lsPendingKey(), []);
        var idx = list.findIndex(function (x) { return x.client_id === item.client_id; });
        if (idx >= 0) { list[idx] = item; } else { list.push(item); }
        lsSet(lsPendingKey(), list);
        return item;
      });
    },

    removePending: function (clientId) {
      return openDB().then(function (db) {
        return new Promise(function (resolve, reject) {
          var tx = db.transaction(STORE_QUEUE, "readwrite");
          tx.objectStore(STORE_QUEUE).delete(clientId);
          tx.oncomplete = function () { resolve(); };
          tx.onerror = function () { reject(tx.error); };
        });
      }).catch(function () {
        var list = lsGet(lsPendingKey(), []).filter(function (x) { return x.client_id !== clientId; });
        lsSet(lsPendingKey(), list);
      });
    },

    saveDraft: function (draft) {
      return openDB().then(function (db) {
        return new Promise(function (resolve, reject) {
          var tx = db.transaction(STORE_META, "readwrite");
          tx.objectStore(STORE_META).put({ key: draftKey(), value: draft });
          tx.oncomplete = function () { resolve(); };
          tx.onerror = function () { reject(tx.error); };
        });
      }).catch(function () {
        lsSet("asha_" + draftKey(), draft);
      });
    },

    loadDraft: function () {
      return openDB().then(function (db) {
        return new Promise(function (resolve) {
          var tx = db.transaction(STORE_META, "readonly");
          var req = tx.objectStore(STORE_META).get(draftKey());
          req.onsuccess = function () { resolve(req.result ? req.result.value : null); };
          req.onerror = function () { resolve(null); };
        });
      }).catch(function () {
        return lsGet("asha_" + draftKey(), null);
      });
    }
  };

  root.AshaIDB = API;
})(typeof window !== "undefined" ? window : global);
