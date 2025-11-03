import re
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext

# ===============================================================
# 1. ANALIZADOR LÉXICO
# ===============================================================
token_spec = [
    ('IF', r'if\b'),
    ('ELSE', r'else\b'),
    ('WHILE', r'while\b'),
    ('BEGIN', r'BEGIN\b'),
    ('END', r'END\b'),
    ('ID', r'[A-Za-z_]\w*'),
    ('NUM', r'\d+(\.\d+)?'),
    ('ASSIGN', r'='),
    ('OP', r'[+\-*/]'),
    ('LPAREN', r'\('),
    ('RPAREN', r'\)'),
    ('COLON', r':'),
    ('SEMICOL', r';'),
    ('NEWLINE', r'\n+'),
    ('SKIP', r'[ \t]+'),
    ('MISMATCH', r'.'),
]
token_regex = '|'.join(f'(?P<{name}>{pattern})' for name, pattern in token_spec)

def lexer(code):
    tokens = []
    for mo in re.finditer(token_regex, code):
        kind = mo.lastgroup
        value = mo.group()
        if kind in ['IF', 'ELSE', 'WHILE', 'BEGIN', 'END']:
            tokens.append((kind, value))
        elif kind == 'ID':
            tokens.append(('ID', value))
        elif kind == 'NUM':
            val = float(value) if '.' in value else int(value)
            tokens.append(('NUM', val))
        elif kind in ['ASSIGN', 'OP', 'LPAREN', 'RPAREN', 'COLON', 'SEMICOL']:
            tokens.append((kind, value))
        elif kind in ['NEWLINE', 'SKIP']:
            continue
        elif kind == 'MISMATCH':
            raise ValueError(f"Carácter inesperado: {value}")
    return tokens


# ===============================================================
# 2. AST (Árbol de Sintaxis Abstracta)
# ===============================================================
class ASTNode:
    def __init__(self, nodetype, value=None, children=None):
        self.nodetype = nodetype
        self.value = value
        self.children = children or []

    def __repr__(self):
        return f"{self.nodetype}({self.value}, {self.children})"


# ===============================================================
# 3. PARSER (Análisis Sintáctico)
# ===============================================================
class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0

    def current(self):
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def match(self, expected):
        token = self.current()
        if token and token[0] == expected:
            self.pos += 1
            return token
        raise SyntaxError(f"Se esperaba {expected}, encontrado {token}")

    def parse(self):
        statements = []
        while self.current():
            statements.append(self.statement())
        return statements

    def statement(self):
        token = self.current()
        if token[0] == 'IF':
            return self.if_stmt()
        elif token[0] == 'WHILE':
            return self.while_stmt()
        elif token[0] == 'ID':
            return self.assign_stmt()
        else:
            raise SyntaxError(f"Sentencia desconocida: {token}")

    def block(self):
        self.match('BEGIN')
        stmts = []
        while self.current() and self.current()[0] != 'END':
            stmts.append(self.statement())
        self.match('END')
        return ASTNode('block', None, stmts)

    def if_stmt(self):
        self.match('IF')
        cond = self.expr()
        self.match('COLON')
        if_block = self.block()
        else_block = ASTNode('block', None, [])
        if self.current() and self.current()[0] == 'ELSE':
            self.match('ELSE')
            self.match('COLON')
            else_block = self.block()
        return ASTNode('if', None, [cond, if_block, else_block])

    def while_stmt(self):
        self.match('WHILE')
        cond = self.expr()
        self.match('COLON')
        block = self.block()
        return ASTNode('while', None, [cond, block])

    def assign_stmt(self):
        idt = self.match('ID')
        self.match('ASSIGN')
        expr = self.expr()
        self.match('SEMICOL')
        return ASTNode('assign', idt[1], [expr])

    def expr(self):
        node = self.term()
        while self.current() and self.current()[0] == 'OP' and self.current()[1] in ['+', '-']:
            op = self.match('OP')
            right = self.term()
            node = ASTNode('binop', op[1], [node, right])
        return node

    def term(self):
        node = self.factor()
        while self.current() and self.current()[0] == 'OP' and self.current()[1] in ['*', '/']:
            op = self.match('OP')
            right = self.factor()
            node = ASTNode('binop', op[1], [node, right])
        return node

    def factor(self):
        token = self.current()
        if token[0] == 'NUM':
            self.match('NUM')
            return ASTNode('num', token[1])
        elif token[0] == 'ID':
            self.match('ID')
            return ASTNode('id', token[1])
        elif token[0] == 'LPAREN':
            self.match('LPAREN')
            node = self.expr()
            self.match('RPAREN')
            return node
        else:
            raise SyntaxError(f"Factor inesperado: {token}")


# ===============================================================
# 4. ANÁLISIS SEMÁNTICO Y TABLA DE SÍMBOLOS
# ===============================================================
symbol_table = {}

def semantic_analysis(ast_nodes):
    symbol_table.clear()
    for node in ast_nodes:
        analyze_node(node)

def analyze_node(node):
    if node.nodetype == 'assign':
        symbol_table[node.value] = {'type': 'var', 'initialized': True}
        analyze_node(node.children[0])
    elif node.nodetype == 'binop':
        analyze_node(node.children[0])
        analyze_node(node.children[1])
    elif node.nodetype == 'id':
        if node.value not in symbol_table:
            symbol_table[node.value] = {'type': 'var', 'initialized': False}
    elif node.nodetype in ['if', 'while', 'block']:
        for child in node.children:
            analyze_node(child)


# ===============================================================
# 5. CÓDIGO INTERMEDIO (3 Direcciones)
# ===============================================================
temp_count = 0
ir_code = []

def new_temp():
    global temp_count
    temp_count += 1
    return f"t{temp_count}"

def generate_code(ast_nodes):
    global ir_code, temp_count
    ir_code, temp_count = [], 0
    for node in ast_nodes:
        gen_stmt(node)
    return ir_code

def gen_stmt(node):
    if node.nodetype == 'assign':
        expr = gen_expr(node.children[0])
        ir_code.append(f"{node.value} = {expr}")
    elif node.nodetype == 'if':
        cond = gen_expr(node.children[0])
        ir_code.append(f"IF NOT {cond} GOTO else_label")
        gen_stmt(node.children[1])
        ir_code.append("else_label:")
        gen_stmt(node.children[2])
    elif node.nodetype == 'while':
        cond = gen_expr(node.children[0])
        ir_code.append(f"WHILE {cond}:")
        gen_stmt(node.children[1])
    elif node.nodetype == 'block':
        for s in node.children:
            gen_stmt(s)

def gen_expr(node):
    if node.nodetype == 'num': return str(node.value)
    if node.nodetype == 'id': return node.value
    if node.nodetype == 'binop':
        l = gen_expr(node.children[0])
        r = gen_expr(node.children[1])
        t = new_temp()
        ir_code.append(f"{t} = {l} {node.value} {r}")
        return t


# ===============================================================
# 6. INTERFAZ GRÁFICA CON TKINTER
# ===============================================================
class CompilerApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Analizador Sintáctico y Semántico - Compiladores UTESA")
        self.geometry("1100x700")
        self.configure(bg="#f4f6fa")

        tk.Label(self, text="Analizador Sintáctico y Semántico", bg="#283593", fg="white",
                 font=("Segoe UI", 14, "bold"), pady=10).pack(fill=tk.X)

        frame_code = tk.Frame(self, bg="#f4f6fa")
        frame_code.pack(fill=tk.X, padx=10, pady=10)
        tk.Label(frame_code, text="Código Fuente:", font=("Segoe UI", 11, "bold"), bg="#f4f6fa").pack(anchor="w")
        self.code_text = scrolledtext.ScrolledText(frame_code, height=10, font=("Consolas", 11))
        self.code_text.pack(fill=tk.X, pady=5)
        self.code_text.insert(tk.END, "x = 5 + 3;\nif x : BEGIN\n    x = x * 2;\nEND\n")

        btn_frame = tk.Frame(self, bg="#f4f6fa")
        btn_frame.pack(pady=5)
        ttk.Button(btn_frame, text="Compilar", command=self.compile_code).grid(row=0, column=0, padx=5)
        ttk.Button(btn_frame, text="Limpiar", command=self.clear_all).grid(row=0, column=1, padx=5)
        ttk.Button(btn_frame, text="Ayuda", command=self.show_help).grid(row=0, column=2, padx=5)

        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        self.txt_tokens = self.create_tab("Tokens")
        self.txt_ast = self.create_tab("Árbol Sintáctico (AST)")
        self.txt_symbols = self.create_tab("Tabla de Símbolos")
        self.txt_ir = self.create_tab("Código Intermedio")

    def create_tab(self, title):
        frame = ttk.Frame(self.tabs)
        self.tabs.add(frame, text=title)
        txt = scrolledtext.ScrolledText(frame, font=("Consolas", 10))
        txt.pack(fill=tk.BOTH, expand=True)
        return txt

    def compile_code(self):
        code = self.code_text.get("1.0", tk.END)
        try:
            tokens = lexer(code)
            parser = Parser(tokens)
            ast_nodes = parser.parse()
            semantic_analysis(ast_nodes)
            ir = generate_code(ast_nodes)
            self.display_results(tokens, ast_nodes, symbol_table, ir)
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def display_results(self, tokens, ast, symtab, ir):
        for t in [self.txt_tokens, self.txt_ast, self.txt_symbols, self.txt_ir]:
            t.delete("1.0", tk.END)
        self.txt_tokens.insert(tk.END, "\n".join(str(t) for t in tokens))
        self.txt_ast.insert(tk.END, "\n".join(str(n) for n in ast))
        self.txt_symbols.insert(tk.END, "\n".join(f"{k}: {v}" for k, v in symtab.items()))
        self.txt_ir.insert(tk.END, "\n".join(ir))

    def clear_all(self):
        self.code_text.delete("1.0", tk.END)
        for t in [self.txt_tokens, self.txt_ast, self.txt_symbols, self.txt_ir]:
            t.delete("1.0", tk.END)

    def show_help(self):
        msg = (
            "📘 Mini Compilador UTESA\n\n"
            "1️⃣ Escribe código con estas estructuras:\n"
            "   - Asignación: x = 5 + 3;\n"
            "   - If/Else:\n"
            "       if x : BEGIN ... END\n"
            "       else : BEGIN ... END\n"
            "   - While:\n"
            "       while x : BEGIN ... END\n\n"
            "2️⃣ Presiona 'Compilar' para analizar.\n"
            "3️⃣ Revisa los resultados en cada pestaña."
        )
        messagebox.showinfo("Ayuda", msg)


if __name__ == "__main__":
    CompilerApp().mainloop()
