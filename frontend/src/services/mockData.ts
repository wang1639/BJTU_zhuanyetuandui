import type {
  Course,
  KnowledgePoint,
  MaterialItem,
  MediaLink,
  ReviewClue,
  Session,
  TimelineItem,
} from '../types'

const sampleSlidePdf =
  'data:application/pdf;base64,JVBERi0xLjQKMSAwIG9iago8PCAvVHlwZSAvQ2F0YWxvZyAvUGFnZXMgMiAwIFIgPj4KZW5kb2JqCjIgMCBvYmoKPDwgL1R5cGUgL1BhZ2VzIC9LaWRzIFszIDAgUl0gL0NvdW50IDEgPj4KZW5kb2JqCjMgMCBvYmoKPDwgL1R5cGUgL1BhZ2UgL1BhcmVudCAyIDAgUiAvTWVkaWFCb3ggWzAgMCA0MDAgMzAwXSAvUmVzb3VyY2VzIDw8IC9Gb250IDw8IC9GMSA0IDAgUiA+PiA+PiAvQ29udGVudHMgNSAwIFIgPj4KZW5kb2JqCjQgMCBvYmoKPDwgL1R5cGUgL0ZvbnQgL1N1YnR5cGUgL1R5cGUxIC9CYXNlRm9udCAvSGVsdmV0aWNhID4+CmVuZG9iago1IDAgb2JqCjw8IC9MZW5ndGggMTkwID4+CnN0cmVhbQpCVCAvRjEgMjAgVGYgNTAgMjQwIFRkIChCaW5hcnkgVHJlZSBUcmF2ZXJzYWxzKSBUaiAvRjEgMTQgVGYgMCAtNDAgVGQgKFByZW9yZGVyOiByb290LCBsZWZ0LCByaWdodCkgVGogMCAtMjUgVGQgKElub3JkZXI6IGxlZnQsIHJvb3QsIHJpZ2h0KSBUaiAwIC0yNSBUZCAoUG9zdG9yZGVyOiBsZWZ0LCByaWdodCwgcm9vdCkgVGogRVQKZW5kc3RyZWFtCmVuZG9iagp4cmVmCjAgNgowMDAwMDAwMDAwIDY1NTM1IGYgCjAwMDAwMDAwMDkgMDAwMDAgbiAKMDAwMDAwMDA1OCAwMDAwMCBuIAowMDAwMDAwMTE1IDAwMDAwIG4gCjAwMDAwMDAyNDEgMDAwMDAgbiAKMDAwMDAwMDMxMSAwMDAwMCBuIAp0cmFpbGVyCjw8IC9TaXplIDYgL1Jvb3QgMSAwIFIgPj4Kc3RhcnR4cmVmCjU1MQolJUVPRgo='

/** demo 专用，与后端样例课次保持一致；额外课次用于覆盖空状态。 */
export const mockCourses: Course[] = [
  {
    id: 'course-data-structures',
    name: '数据结构',
    course_code: 'CS-DS',
    session_count: 2,
  },
  {
    id: 'course-computer-network',
    name: '计算机网络',
    course_code: 'CS-NET',
    session_count: 1,
  },
]

export const mockSessionsByCourse: Record<string, Session[]> = {
  'course-data-structures': [
    {
      id: 'session-ds-tree',
      title: '二叉树的遍历',
      date: '2026-12-16',
      material_status: 'completed',
    },
    {
      id: 'session-ds-stack',
      title: '栈与队列',
      date: '2026-12-09',
      material_status: 'completed',
    },
  ],
  'course-computer-network': [
    {
      id: 'session-net-tcp',
      title: 'TCP 连接管理',
      date: '2026-12-10',
      material_status: 'pending',
    },
  ],
}

export const mockTimelineBySession: Record<string, TimelineItem[]> = {
  'session-ds-tree': [
    {
      start_time: 42.5,
      end_time: 69,
      transcript:
        '先序遍历先访问根结点，再遍历左子树和右子树。中序遍历在两棵子树之间访问根结点，后序遍历最后访问根结点。',
      slide_id: null,
      page: null,
      note_excerpt: null,
      question_mark: null,
      knowledge_point_ids: ['kp-ds-traversal'],
    },
    {
      start_time: 58,
      end_time: 58,
      transcript: null,
      slide_id: null,
      page: null,
      note_excerpt: '先序是根、左、右。中序是左、根、右。',
      question_mark: null,
      knowledge_point_ids: ['kp-ds-traversal'],
    },
    {
      start_time: 74,
      end_time: 96,
      transcript:
        '递归遍历遇到空结点直接返回。先序、中序和后序的递归结构相同，只改变访问根结点的位置。',
      slide_id: null,
      page: null,
      note_excerpt: null,
      question_mark: null,
      knowledge_point_ids: ['kp-ds-recursion'],
    },
    {
      start_time: null,
      end_time: null,
      transcript: null,
      slide_id: 'slide-ds-001',
      page: 1,
      note_excerpt: null,
      question_mark: null,
      knowledge_point_ids: ['kp-ds-traversal'],
    },
    {
      start_time: null,
      end_time: null,
      transcript: null,
      slide_id: null,
      page: null,
      note_excerpt: null,
      question_mark: '后序遍历什么时候访问根结点？',
      knowledge_point_ids: ['kp-ds-traversal'],
    },
  ],
  'session-ds-stack': [],
  'session-net-tcp': [],
}

export const mockMaterialsBySession: Record<string, MaterialItem[]> = {
  'session-ds-tree': [
    {
      material_id: 'material-ds-transcript',
      type: 'transcript',
      filename: 'binary-tree-transcript.txt',
      status: 'completed',
      file_url: null,
      caption: null,
    },
    {
      material_id: 'material-ds-slide',
      type: 'slide',
      filename: 'binary-tree.pdf',
      status: 'completed',
      file_url: null,
      caption: null,
    },
    {
      material_id: 'material-ds-note',
      type: 'note',
      filename: 'binary-tree-notes.md',
      status: 'completed',
      file_url: null,
      caption: '先序是根、左、右。中序是左、根、右。',
    },
  ],
  'session-ds-stack': [],
  'session-net-tcp': [],
}

export const mockMediaLinksBySession: Record<string, MediaLink[]> = {
  'session-ds-tree': [],
  'session-ds-stack': [],
  'session-net-tcp': [],
}

export const mockKnowledgePoints: KnowledgePoint[] = [
  {
    id: 'kp-ds-traversal',
    name: '二叉树的遍历',
    course_id: 'course-data-structures',
    chapter_id: 'chapter-ds-tree',
  },
  {
    id: 'kp-ds-threading',
    name: '线索二叉树',
    course_id: 'course-data-structures',
    chapter_id: 'chapter-ds-tree',
  },
  {
    id: 'kp-ds-recursion',
    name: '遍历的递归实现',
    course_id: 'course-data-structures',
    chapter_id: 'chapter-ds-tree',
  },
]

export const mockClues: ReviewClue[] = [
  {
    id: 'clue-ds-recursion',
    knowledge_point: '遍历的递归实现',
    prompt: '请回忆「遍历的递归实现」中关于「空结点」的讲解，并补写要点。',
    reason: '关联的课堂转写提到了「空结点」，关联笔记中未找到该关键词。',
    status: 'pending',
    confidence: null,
    student_answer: null,
    modified_text: null,
    evidence: [
      {
        type: 'transcript',
        start_time: 74,
        end_time: 96,
        text: '递归遍历遇到空结点直接返回。先序、中序和后序的递归结构相同，只改变访问根结点的位置。',
      },
    ],
  },
  {
    id: 'clue-ds-traversal',
    knowledge_point: '二叉树的遍历',
    prompt: '请用自己的话回答「后序遍历什么时候访问根结点？」',
    reason: '「二叉树的遍历」关联了学生记录的疑问。',
    status: 'pending',
    confidence: null,
    student_answer: null,
    modified_text: null,
    evidence: [
      {
        type: 'transcript',
        start_time: 42.5,
        end_time: 69,
        text: '先序遍历先访问根结点，再遍历左子树和右子树。中序遍历在两棵子树之间访问根结点，后序遍历最后访问根结点。',
      },
      {
        type: 'slide',
        page: 1,
        file_url: sampleSlidePdf,
      },
      {
        type: 'note',
        text: '先序是根、左、右。中序是左、根、右。',
      },
      {
        type: 'question_mark',
        timestamp: null,
        text: '后序遍历什么时候访问根结点？',
      },
    ],
  },
]
