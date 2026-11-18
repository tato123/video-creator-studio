## B1
If you watch Claude Code work, there's a rhythm to it. It runs a command, then stops to read the output. It opens a file, then stops to read that. It makes an edit, and stops again.

Code Mode changes that rhythm. It's a new experimental feature where, instead of asking for tool calls one at a time, Claude writes a piece of JavaScript that makes them.

In this video: how it works, how to turn it on, and the limits you should know about first.
## B2
Here's the usual loop. Claude asks for a tool call, like a search. Claude Code runs it, and Claude reads the result before it decides what to do next. Then the edit. Then the tests. Three tool calls, and Claude reads three results.

With Code Mode on, you still describe the task in a prompt. The difference is that Claude writes one piece of JavaScript that makes all three calls, and Claude Code runs that code in your session.

That one piece of code can run commands in parallel, use one result in the next call, and return only the part of the output that Claude needs to read.
## B3
This is the example from the docs. You ask Claude to raise a retry limit, and it might write this.

The first line uses ripgrep to find which files in src define retryPolicy. The second takes the first match. The third edits that file: max attempts goes from three to five. And the last line runs the tests, then returns two things to Claude: the path of the file it edited, and the test output.

Look at what didn't happen. Claude never stopped to read the search result. It went straight from the search into the edit, inside the code.
## B4
One thing to know before you try it. In the conversation, you don't see that JavaScript. You see the tool calls it made, like the diff for the edit.

To read the code, press Control-O. That opens the transcript viewer, where each piece of code shows up as a collapsed Code row with a hint for how to expand it. Press Control-O again to go back to the conversation.
## B5
So when is it worth turning on? The docs say to try it on tasks that take many related tool calls, and they give three examples.

A change that repeats across many files. A search whose results need filtering before Claude reads them. And several independent commands that can run at the same time.

If your task sounds like "go through every file and do this", that's the kind of task to try it on.
## B6
Turning it on takes a minute. First, check your version with claude dash dash version. You need 2.1.323 or later. If you're behind, run claude update.

Next, start Claude Code with one environment variable set to 1: CLAUDE_CODE_EXPERIMENTAL_CODE_MODE. Set it in your shell to try it out. If you want it on for every new session, put it in your user settings instead.

Before your first Code Mode session, Claude Code asks you to confirm. Choose "Yes, turn on Code Mode". It restarts, and near the top of the session you'll see a line that says Code Mode, experimental, is on.

Now give it a task with a lot of tool calls. The docs suggest this one: read every Markdown file in this project and list the links that point to local files that don't exist. When it's done, press Control-O and read the code it wrote.
## B7
Now the fine print, because this is experimental. It's off by default, and it may change or be removed in any release.

It works in one place: an interactive Claude session in a terminal. Not dash-p, not the Agent SDK, not the VS Code panel, not the Desktop app, not cloud sessions.

You need a Claude subscription or a Console account. It doesn't work through a gateway or a cloud provider like Bedrock, Google Cloud or Foundry. And you need a supported model: Opus 5.5, Sonnet 5.5, Haiku 5.5 or Fable 5.2.

While Code Mode is on, you can't use Remote Control, Claude in Chrome or computer use. And you can only resume the session in the terminal, with Code Mode still on.

There are a few more requirements in the docs. I'll link the page below.
## B8
The section I'd read twice is permissions, because Code Mode changes when things get checked.

Here's what stays the same. Every tool call the code makes still goes through your deny rules, your ask rules and your PreToolUse hooks, under the tool's usual name, like Bash.

What changes is the review on top of that. In auto mode, the classifier reviews each piece of code once, before it runs. It doesn't review each tool call. And it can't see values computed at run time, like a file path taken from search output. So if there's a call you must control, keep a rule or a hook for it.

In the other permission modes, the code starts without a review, and you're prompted for each tool call that would prompt you in that mode.

One tip if you write hooks. In Code Mode, a git push in a folder named app can reach your hook as cd app, and-and, git push. So make your hook check each part of a command, the way Bash rules do.
## B9
Long-running code works two ways. If Claude waits for the code, it answers after the code finishes, and the code stops after ten minutes. That includes any time you spend at a permission prompt.

If the code runs in the background, you can keep talking to Claude, and the code can run for up to two hours. To get background code, start your session in auto mode or bypass-permissions mode.
## B10
If you set the variable and nothing changes, look near the top of the session. When Claude Code starts without Code Mode, it shows a line that says Code Mode, experimental, isn't available, and the reason follows on the same line. Slash status shows it too.

The docs have a table with a fix for each reason. If there's no line at all, check your version, then check that the variable really is set to 1.
## B11
That's Code Mode. You write the same prompts, and Claude writes one piece of JavaScript to make the tool calls instead of asking for them one at a time.

Try it in a project you know, on a task with a lot of tool calls, and press Control-O to read what it wrote. If something's off, run slash feedback. And to turn it off, remove the variable or set it to 0, then start a new session.
