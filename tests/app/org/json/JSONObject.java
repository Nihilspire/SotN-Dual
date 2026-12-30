package org.json;

import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.Map;

/** Android's org.json for tests/app, as much of it as the app and the phone use: same order, same way of writing ("/" as "\/", whole doubles
 *  without a point), null taken for "remove". */
public class JSONObject {
    public static final Object NULL = new Object() {
        @Override public boolean equals(Object o) { return o == this || o == null; }
        @Override public int hashCode() { return 0; }
        @Override public String toString() { return "null"; }
    };
    final LinkedHashMap<String, Object> m = new LinkedHashMap<>();

    public JSONObject() {}
    public JSONObject(Map<?, ?> from) { for (Map.Entry<?, ?> e : from.entrySet()) m.put(String.valueOf(e.getKey()), wrap(e.getValue())); }
    public JSONObject(String s) throws JSONException {
        Object o = new Reader(s).all();
        if (!(o instanceof JSONObject)) throw new JSONException("Value " + o + " cannot be converted to JSONObject");
        m.putAll(((JSONObject) o).m);
    }
    public JSONObject put(String k, Object v) throws JSONException {
        if (k == null) throw new JSONException("Names must be non-null");
        if (v == null) m.remove(k);
        else {
            if (v instanceof Number && (Double.isNaN(((Number) v).doubleValue()) || Double.isInfinite(((Number) v).doubleValue()))) throw new JSONException("Forbidden numeric value: " + v);
            m.put(k, v);
        }
        return this;
    }
    public JSONObject put(String k, boolean v) throws JSONException { return put(k, (Object) v); }
    public JSONObject put(String k, int v) throws JSONException { return put(k, (Object) v); }
    public JSONObject put(String k, long v) throws JSONException { return put(k, (Object) v); }
    public JSONObject put(String k, double v) throws JSONException { return put(k, (Object) v); }

    public boolean has(String k) { return m.containsKey(k); }
    public boolean isNull(String k) { Object v = m.get(k); return v == null || v == NULL; }
    public int length() { return m.size(); }
    public Iterator<String> keys() { return m.keySet().iterator(); }
    public Object opt(String k) { return m.get(k); }
    public Object get(String k) throws JSONException { Object v = m.get(k); if (v == null) throw new JSONException("No value for " + k); return v; }
    public Object remove(String k) { return m.remove(k); }
    public String getString(String k) throws JSONException { return String.valueOf(get(k)); }
    public int getInt(String k) throws JSONException { Integer v = whole(get(k)); if (v == null) throw new JSONException("Value at " + k + " is not a number"); return v; }
    public JSONObject getJSONObject(String k) throws JSONException { Object v = get(k); if (v instanceof JSONObject) return (JSONObject) v; throw new JSONException("Value at " + k + " is not an object"); }
    public JSONArray getJSONArray(String k) throws JSONException { Object v = get(k); if (v instanceof JSONArray) return (JSONArray) v; throw new JSONException("Value at " + k + " is not an array"); }
    public boolean optBoolean(String k) { return optBoolean(k, false); }
    public boolean optBoolean(String k, boolean d) {
        Object v = m.get(k);
        if (v instanceof Boolean) return (Boolean) v;
        return "true".equalsIgnoreCase(String.valueOf(v)) || !"false".equalsIgnoreCase(String.valueOf(v)) && d;
    }
    public int optInt(String k) { return optInt(k, 0); }
    public int optInt(String k, int d) { Integer v = whole(m.get(k)); return v == null ? d : v; }
    public long optLong(String k, long d) { Object v = m.get(k); try { return v instanceof Number ? ((Number) v).longValue() : v instanceof String ? (long) Double.parseDouble((String) v) : d; } catch (NumberFormatException e) { return d; } }
    public double optDouble(String k, double d) { Object v = m.get(k); try { return v instanceof Number ? ((Number) v).doubleValue() : v instanceof String ? Double.parseDouble((String) v) : d; } catch (NumberFormatException e) { return d; } }
    public String optString(String k) { return optString(k, ""); }
    public String optString(String k, String d) { Object v = m.get(k); return v == null ? d : String.valueOf(v); }
    public JSONObject optJSONObject(String k) { Object v = m.get(k); return v instanceof JSONObject ? (JSONObject) v : null; }
    public JSONArray optJSONArray(String k) { Object v = m.get(k); return v instanceof JSONArray ? (JSONArray) v : null; }
    static Integer whole(Object v) {
        if (v instanceof Number) return ((Number) v).intValue();
        try { return v instanceof String ? (Integer) (int) Double.parseDouble((String) v) : null; } catch (NumberFormatException e) { return null; }
    }

    @Override public String toString() {
        StringBuilder b = new StringBuilder("{");
        for (Map.Entry<String, Object> e : m.entrySet()) { if (b.length() > 1) b.append(','); b.append(quote(e.getKey())).append(':'); write(b, e.getValue()); }
        return b.append('}').toString();
    }
    static void write(StringBuilder b, Object v) {
        if (v == null || v == NULL) b.append("null");
        else if (v instanceof Boolean || v instanceof JSONObject || v instanceof JSONArray) b.append(v);
        else if (v instanceof Number) {
            double d = ((Number) v).doubleValue();
            b.append(d == (long) d && !(v instanceof Long) && Math.abs(d) < 1e15 ? Long.toString((long) d) : v.toString());
        } else b.append(quote(v.toString()));
    }
    public static String quote(String s) {
        if (s == null) return "\"\"";
        StringBuilder b = new StringBuilder("\"");
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            switch (c) {
                case '"': case '\\': case '/': b.append('\\').append(c); break;
                case '\t': b.append("\\t"); break;
                case '\b': b.append("\\b"); break;
                case '\n': b.append("\\n"); break;
                case '\r': b.append("\\r"); break;
                case '\f': b.append("\\f"); break;
                default: if (c <= 0x1F) b.append(String.format("\\u%04x", (int) c)); else b.append(c);
            }
        }
        return b.append('"').toString();
    }
    public static Object wrap(Object o) {
        if (o == null) return NULL;
        if (o instanceof JSONObject || o instanceof JSONArray || o instanceof Boolean || o instanceof Number || o instanceof String || o == NULL) return o;
        if (o instanceof Map) return new JSONObject((Map<?, ?>) o);
        if (o instanceof java.util.Collection) return new JSONArray((java.util.Collection<?>) o);
        if (o.getClass().isArray()) { JSONArray a = new JSONArray(); for (int i = 0; i < java.lang.reflect.Array.getLength(o); i++) a.put(wrap(java.lang.reflect.Array.get(o, i))); return a; }
        return o.toString();
    }

    /** reads JSON text */
    static final class Reader {
        private final String s; private int i;
        Reader(String s) { this.s = s == null ? "" : s; }
        Object all() throws JSONException { return value(); }
        private void space() { while (i < s.length() && s.charAt(i) <= ' ') i++; }
        private JSONException bad(String w) { return new JSONException(w + " at character " + i + " of " + (s.length() > 200 ? s.substring(0, 200) : s)); }
        private char next() throws JSONException { space(); if (i >= s.length()) throw bad("End of input"); return s.charAt(i++); }
        private Object value() throws JSONException {
            char c = next();
            if (c == '{') {
                JSONObject o = new JSONObject();
                if (next() == '}') return o;
                i--;
                while (true) {
                    if (next() != '"') throw bad("Names must be quoted");
                    String k = str();
                    if (next() != ':') throw bad("Expected ':'");
                    o.m.put(k, value());
                    char e = next();
                    if (e == '}') return o;
                    if (e != ',') throw bad("Unterminated object");
                }
            }
            if (c == '[') {
                JSONArray a = new JSONArray();
                if (next() == ']') return a;
                i--;
                while (true) {
                    a.put(value());
                    char e = next();
                    if (e == ']') return a;
                    if (e != ',') throw bad("Unterminated array");
                }
            }
            if (c == '"') return str();
            int from = i - 1;
            while (i < s.length() && ",]} \t\r\n:".indexOf(s.charAt(i)) < 0) i++;
            String w = s.substring(from, i);
            if (w.equals("null")) return NULL;
            if (w.equals("true")) return true;
            if (w.equals("false")) return false;
            try {
                if (w.indexOf('.') < 0 && w.indexOf('e') < 0 && w.indexOf('E') < 0) { long l = Long.parseLong(w); return l == (int) l ? (Object) (int) l : (Object) l; }
                return Double.parseDouble(w);
            } catch (NumberFormatException e) { throw bad("Not a value: " + w); }
        }
        private String str() throws JSONException {
            StringBuilder b = new StringBuilder();
            while (i < s.length()) {
                char c = s.charAt(i++);
                if (c == '"') return b.toString();
                if (c != '\\') { b.append(c); continue; }
                c = s.charAt(i++);
                if (c == 'u') { b.append((char) Integer.parseInt(s.substring(i, i + 4), 16)); i += 4; }
                else b.append(c == 'n' ? '\n' : c == 't' ? '\t' : c == 'r' ? '\r' : c == 'b' ? '\b' : c == 'f' ? '\f' : c);
            }
            throw bad("Unterminated string");
        }
    }
}
