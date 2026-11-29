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

  var API = {
    getPending: function () {
      return openDB().then(function (db) {
        return new Promise(function (resolve, reject) {
          var tx = db.transaction(STORE_QUEUE, "readonly");
          var req = tx.objectStore(STORE_QUEUE).getAll();
          req.onsuccess = function () { resolve(req.result || []); };
          req.onerror = function () { reject(req.error); };
        });
      }).catch(function () {
        return lsGet("asha_pending_visits", []);
      });
    },

    addPending: function (item) {
      if (!item.client_id) {
        item.client_id = "cid-" + Date.now() + "-" + Math.random().toString(36).slice(2, 8);
      }
      return openDB().then(function (db) {
        return new Promise(function (resolve, reject) {
          var tx = db.transaction(STORE_QUEUE, "readwrite");
          tx.objectStore(STORE_QUEUE).put(item);
          tx.oncomplete = function () { resolve(item); };
          tx.onerror = function () { reject(tx.error); };
        });
      }).catch(function () {
        var list = lsGet("asha_pending_visits", []);
        var idx = list.findIndex(function (x) { return x.client_id === item.client_id; });
        if (idx >= 0) { list[idx] = item; } else { list.push(item); }
        lsSet("asha_pending_visits", list);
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
        var list = lsGet("asha_pending_visits", []).filter(function (x) { return x.client_id !== clientId; });
        lsSet("asha_pending_visits", list);
      });
    },

    saveDraft: function (draft) {
      return openDB().then(function (db) {
        return new Promise(function (resolve, reject) {
          var tx = db.transaction(STORE_META, "readwrite");
          tx.objectStore(STORE_META).put({ key: "draft", value: draft });
          tx.oncomplete = function () { resolve(); };
          tx.onerror = function () { reject(tx.error); };
        });
      }).catch(function () {
        lsSet("asha_draft", draft);
      });
    },

    loadDraft: function () {
      return openDB().then(function (db) {
        return new Promise(function (resolve) {
          var tx = db.transaction(STORE_META, "readonly");
          var req = tx.objectStore(STORE_META).get("draft");
          req.onsuccess = function () { resolve(req.result ? req.result.value : null); };
          req.onerror = function () { resolve(null); };
        });
      }).catch(function () {
        return lsGet("asha_draft", null);
      });
    }
  };

  root.AshaIDB = API;
})(typeof window !== "undefined" ? window : global);
