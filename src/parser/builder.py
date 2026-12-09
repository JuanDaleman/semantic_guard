"""Traducción del árbol ANTLR al contrato de Fase 1."""

from src.contracts import ast_nodes as ast

from .generated.MiniJavaVisitor import MiniJavaVisitor


def position(ctx):
    return ctx.start.line, ctx.start.column


class ASTBuilder(MiniJavaVisitor):
    def visitProgram(self, ctx):
        return ast.ProgramNode(*position(ctx), tuple(map(self.visit, ctx.method())))

    def visitMethod(self, ctx):
        return ast.FunctionDeclNode(
            *position(ctx), ctx.ID().getText(), ast.ValueType(ctx.valueType().getText()),
            tuple(map(self.visit, ctx.param())), self.visit(ctx.block()),
        )

    def visitParam(self, ctx):
        return ast.ParamNode(*position(ctx), ctx.ID().getText(), ast.ValueType(ctx.valueType().getText()))

    def visitBlock(self, ctx):
        return ast.BlockNode(*position(ctx), tuple(map(self.visit, ctx.statement())))

    def visitDeclaration(self, ctx):
        initializer = self.visit(ctx.expr()) if ctx.expr() else None
        return ast.VarDeclNode(
            *position(ctx), ctx.ID().getText(), ast.ValueType(ctx.valueType().getText()), initializer
        )

    def visitAssignment(self, ctx):
        target = ast.VarRefNode(*position(ctx), ctx.ID().getText())
        return ast.AssignStmtNode(*position(ctx), target, self.visit(ctx.expr()))

    def visitReturnStatement(self, ctx):
        return ast.ReturnStmtNode(*position(ctx), self.visit(ctx.expr()))

    def visitBranch(self, ctx):
        alternate = None
        if ctx.branch():
            nested = self.visit(ctx.branch())
            alternate = ast.BlockNode(nested.line, nested.column, (nested,))
        elif ctx.block(1):
            alternate = self.visit(ctx.block(1))
        return ast.IfStmtNode(*position(ctx), self.visit(ctx.expr()), self.visit(ctx.block(0)), alternate)

    def visitExpr(self, ctx):
        condition = self.visit(ctx.disjunction())
        if ctx.expr():
            return ast.ConditionalExprNode(
                *position(ctx), condition, self.visit(ctx.expr(0)), self.visit(ctx.expr(1))
            )
        return condition

    def _binary(self, ctx):
        children = iter(ctx.getChildren())
        left = self.visit(next(children))
        for operator in children:
            right = self.visit(next(children))
            left = ast.BinaryExprNode(*position(ctx), ast.BinaryOp(operator.getText()), left, right)
        return left

    visitDisjunction = visitConjunction = visitEquality = _binary
    visitRelation = visitAdditive = visitProduct = _binary

    def visitUnary(self, ctx):
        if ctx.primary():
            return self.visit(ctx.primary())
        if ctx.MIN_MAG():
            token = ctx.MIN_MAG().symbol
            operand = ast.LiteralNode(token.line, token.column, int(token.text))
        else:
            operand = self.visit(ctx.unary())
        return ast.UnaryExprNode(*position(ctx), ast.UnaryOp(ctx.start.text), operand)

    def visitPrimary(self, ctx):
        if ctx.expr():
            return self.visit(ctx.expr())
        if ctx.ID():
            return ast.VarRefNode(*position(ctx), ctx.start.text)
        value = int(ctx.start.text) if ctx.DECIMAL() else ctx.start.text == "true"
        return ast.LiteralNode(*position(ctx), value)
