// SPDX-License-Identifier: MPL-2.0
import swift

// Identify source-located declarations, calls and references by module, kind and span.
// Multiple architecture copies at the same Swift source span count once.
from AstNode node, Decl owner, Location loc, string moduleName, string path, string kind
where
  (
    node instanceof Decl and owner = node
    or
    (
      node instanceof CallExpr or
      node instanceof DeclRefExpr or
      node instanceof MemberRefExpr
    ) and
    owner = node.getEnclosingDecl()
  ) and
  loc = node.getLocation() and
  path = loc.getFile().getRelativePath() and
  path.regexpMatch("(TeachingTimer|TeachingTimerComplications|PhoneSupport)/.+[.]swift") and
  moduleName = owner.getModule().getName() and
  kind = node.getAPrimaryQlClass()
select moduleName as swiftModule, path as file, kind as nodeKind,
  loc.getStartLine() as startLine, loc.getStartColumn() as startColumn,
  loc.getEndLine() as endLine, loc.getEndColumn() as endColumn
