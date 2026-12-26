\NeedsTeXFormat{LaTeX2e}
\ProvidesClass{smia}[2026/12/25 Shared report class]
% It holds layout and commands only. Fonts, colours and logos come from the
% style, in smia-style.tex.

\LoadClass[12pt,a4paper]{article}

\RequirePackage{iftex}
\RequireXeTeX
\RequirePackage{fontspec}
\RequirePackage{graphicx}
\RequirePackage[table,dvipsnames]{xcolor}
\RequirePackage{fancyhdr}
\RequirePackage{lastpage}
\RequirePackage[margin=2.5cm,headheight=50pt,headsep=15pt,footskip=30pt]{geometry}
\RequirePackage{array,tabularx,longtable,booktabs}
\RequirePackage{enumitem}
\RequirePackage{listings}
\emergencystretch=2em

% ---------------------------------------------------------------------------
% Set in the document
% ---------------------------------------------------------------------------
\makeatletter
\newcommand{\rap@field}[1]{%
  \expandafter\def\csname @#1\endcsname{}%
  \expandafter\newcommand\csname #1\endcsname[1]{%
    \expandafter\def\csname @#1\endcsname{##1}}}
\rap@field{reporttitle}
\rap@field{projectname}
\rap@field{projectlogo}      % replaces \projectname in the header
\rap@field{coverkind}        % line above the name on the cover
\rap@field{covertagline}
\rap@field{reportsubtitle}
\rap@field{missionpatch}     % round patch at the top of the cover
\rap@field{reportlocation}
\rap@field{contactinfo}      % the style sets a default
\def\@orglogo{logo-full}
\newcommand{\orglogo}[1]{\def\@orglogo{#1}}   % empty for no logo
% A faint picture behind the cover: its file, and how solid it is from 0 to 1.
\def\rap@watermark{}
\newcommand{\coverwatermark}[2]{%
  \RequirePackage{tikz}%
  \def\rap@watermark{%
    \begin{tikzpicture}[remember picture,overlay]
      \node[opacity=#2,inner sep=0pt] at (current page.center)
        {\includegraphics[height=.62\paperheight,width=.8\paperwidth,keepaspectratio]{#1}};
    \end{tikzpicture}}}
\def\@coverphoto{}
\def\@coverphotowidth{12cm}
\newcommand{\coverphoto}[2][12cm]{\def\@coverphotowidth{#1}\def\@coverphoto{#2}}
\def\@orgnameone{}
\def\@orgnametwo{}
\newcommand{\orgname}[2]{\def\@orgnameone{#1}\def\@orgnametwo{#2}}

% ---------------------------------------------------------------------------
% The style
% ---------------------------------------------------------------------------
\newif\ifrap@fontset
\newcommand{\trymainfont}[1]{%
  \ifrap@fontset\else
    \IfFontExistsTF{#1}{\setmainfont{#1}\setsansfont{#1}\rap@fontsettrue}{}%
  \fi}
\input{smia-style}
\ifrap@fontset\else
  \ClassError{smia}{None of the fonts in the style is installed}{}
\fi

% ---------------------------------------------------------------------------
% Cover
% ---------------------------------------------------------------------------
\newcommand{\makecoverpage}{%
  \begingroup
  \thispagestyle{empty}
  \begin{center}
  \rap@watermark\par
  \ifx\@missionpatch\@empty
    \ifx\@orglogo\@empty
      \vspace*{7cm}
    \else
      \includegraphics[width=10cm,height=7cm,keepaspectratio]{\@orglogo}\par
      \vspace{3.4cm}
    \fi
  \else
    \includegraphics[width=6.5cm]{\@missionpatch}\par
    \vspace{3.4cm}
  \fi
  \ifx\@coverkind\@empty
    {\sffamily\Huge\bfseries \@reporttitle \par}
  \else
    {\sffamily\Huge\bfseries \@coverkind \par}
    {\sffamily\Huge\bfseries \@projectname \par}
  \fi
  \ifx\@covertagline\@empty\else
    \vspace{1cm}
    {\sffamily\large \@covertagline \par}
  \fi
  \ifx\@reportsubtitle\@empty\else
    \vspace{1cm}
    {\sffamily\bfseries \@reportsubtitle \par}
  \fi
  \vfill
  \ifx\@coverphoto\@empty\else
    \includegraphics[width=\@coverphotowidth]{\@coverphoto}\par
    \vfill
  \fi
  \ifx\@missionpatch\@empty\else\ifx\@orglogo\@empty\else
    \includegraphics[height=1.3cm]{\@orglogo}\par
    \vspace{0.6cm}
  \fi\fi
  \@orgnameone
  \ifx\@orgnametwo\@empty\else \\ \@orgnametwo \fi
  \par
  \vspace{0.6cm}
  \ifx\@reportlocation\@empty\else \@reportlocation, \fi \@date
  \par
  \ifx\@contactinfo\@empty\else
    \vspace{0.8cm}
    {\small \@contactinfo \par}
  \fi
  \end{center}
  \endgroup
  \newpage
  \pagenumbering{roman}
  \pagestyle{plain}
}
\makeatother

% ---------------------------------------------------------------------------
% Header / footer
% ---------------------------------------------------------------------------
\pagestyle{fancy}
\fancyhf{}
\renewcommand{\headrulewidth}{0.6pt}
\renewcommand{\footrulewidth}{0.6pt}

% Logos are set to the cap-height of the header title text (\large\bfseries),
% not a full 1em, since 1em includes ascender/descender space and looks
% oversized next to the text.
\makeatletter
\newlength{\rap@logoheight}
\settoheight{\rap@logoheight}{\large\bfseries X}

\fancyhead[L]{%
  \large\bfseries
  \ifx\@projectlogo\@empty
    \@projectname
  \else
    \raisebox{0pt}{\includegraphics[height=\rap@logoheight]{\@projectlogo}}
  \fi
}
\fancyhead[C]{\large\bfseries \@reporttitle}
% A logo that is not much wider than it is high can't be read that small. The
% header then has the symbol instead, 1 cm high.
\def\rap@fulllogo{logo-full}
\newsavebox{\rap@logobox}
\newcommand{\rap@headerlogo}{%
  \sbox{\rap@logobox}{\includegraphics[height=\rap@logoheight]{\@orglogo}}%
  \ifdim\wd\rap@logobox<3\rap@logoheight
    \ifx\@orglogo\rap@fulllogo \def\@orglogo{logo-symbol}\fi
    \includegraphics[height=1cm]{\@orglogo}%
  \else
    \usebox{\rap@logobox}%
  \fi}
\fancyhead[R]{\ifx\@orglogo\@empty\else\rap@headerlogo\fi}
\makeatother

\fancyfoot[C]{\thepage/\pageref{LastPage}}

% ---------------------------------------------------------------------------
% Front matter / main matter switch, for use after \makecoverpage and
% \tableofcontents: front matter (cover, TOC, abstract) is unnumbered or
% roman-numbered with no running header; \reportmainmatter starts the
% arabic-numbered body with the header/footer defined above.
% ---------------------------------------------------------------------------
\newcommand{\reportmainmatter}{%
  \newpage
  \pagenumbering{arabic}
  \pagestyle{fancy}
}

% ---------------------------------------------------------------------------
% \vsection / \vsubsection: like \section*/\subsection* (no auto-numbering,
% since headings already carry their own § numbering), but still add an
% entry to the table of contents.
% ---------------------------------------------------------------------------
\newcommand{\vsection}[1]{\section*{#1}\addcontentsline{toc}{section}{#1}}
\newcommand{\vsubsection}[1]{\subsection*{#1}\addcontentsline{toc}{subsection}{#1}}

% ---------------------------------------------------------------------------
% Tables, lists, code and links
% ---------------------------------------------------------------------------
% \leavevmode: a cell that starts with \color would otherwise move down a line.
\newcolumntype{L}[1]{>{\raggedright\arraybackslash\leavevmode}p{#1}}
\newcolumntype{C}[1]{>{\centering\arraybackslash\leavevmode}p{#1}}
\newcolumntype{R}[1]{>{\raggedleft\arraybackslash\leavevmode}p{#1}}
\newcommand{\rowlight}{\rowcolor{tint}}
\setlist{itemsep=2pt,topsep=4pt}
\lstset{
  basicstyle=\ttfamily\footnotesize, breaklines=true, frame=single,
  columns=fullflexible, keepspaces=true, showstringspaces=false,
  xleftmargin=0.5em, xrightmargin=0.5em}
\RequirePackage{hyperref}
\hypersetup{colorlinks=true, linkcolor=primary, urlcolor=primary,
  citecolor=primary, bookmarksnumbered=true}
